"""
Options payantes des pros :
- Booster (RG13) : 2 500 XAF / 30 jours, activé au paiement, ajouté à la suite du Booster en cours ;
- badge Vérifié (RG14) : 1 250 XAF / 30 jours, contrôlé à la main par l'équipe,
  une seule demande ouverte à la fois, remboursé en cas de refus.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Max
from django.urls import reverse
from django.utils import timezone

from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.notifications.services import notify, notify_staff
from apps.payments.models import Payment
from apps.payments.services import PaymentError, create_payment, refund_payment

from .models import BoostSubscription, PlatformSettings, VerificationRequest


class OptionError(Exception):
    pass


def _month(platform: PlatformSettings) -> timedelta:
    return timedelta(days=platform.month_days)


# --- Booster ------------------------------------------------------------------------------


def boost_end(user):
    """Fin du Booster en cours (ou programmé), sinon None."""
    end = BoostSubscription.objects.filter(user=user, is_cancelled=False, ends_at__gt=timezone.now()).aggregate(
        end=Max("ends_at")
    )["end"]
    return end


def is_boosted(user) -> bool:
    now = timezone.now()
    return BoostSubscription.objects.filter(
        user=user, is_cancelled=False, starts_at__lte=now, ends_at__gt=now
    ).exists()


def start_booster_purchase(user) -> Payment:
    platform = PlatformSettings.load()
    return create_payment(
        payer=user,
        purpose=Payment.Purpose.BOOSTER,
        amount=platform.booster_price,
        description=f"Booster MITRUN · {platform.month_days} jours",
        return_url=reverse("finance:pro_options"),
    )


def activate_booster(payment: Payment) -> BoostSubscription:
    platform = PlatformSettings.load()
    now = timezone.now()
    current_end = boost_end(payment.payer)
    starts_at = max(now, current_end) if current_end else now
    boost, _ = BoostSubscription.objects.get_or_create(
        payment=payment,
        defaults={"user": payment.payer, "starts_at": starts_at, "ends_at": starts_at + _month(platform)},
    )
    notify(
        payment.payer,
        Notification.Kind.BOOSTER_ACTIVATED,
        f"Booster activé jusqu'au {timezone.localtime(boost.ends_at):%d/%m/%Y}",
        "Tes offres sont marquées « Sponsorisé » et mises en avant dans le fil, à l'accueil et dans les recherches.",
        url=reverse("finance:pro_options"),
    )
    return boost


def cancel_booster(payment: Payment) -> None:
    BoostSubscription.objects.filter(payment=payment).update(is_cancelled=True)


# --- Badge Vérifié ----------------------------------------------------------------------------


def verified_until(user):
    now = timezone.now()
    return (
        VerificationRequest.objects.filter(
            user=user, status=VerificationRequest.Status.APPROVED, ends_at__gt=now
        ).aggregate(end=Max("ends_at"))["end"]
    )


def is_verified(user) -> bool:
    now = timezone.now()
    return VerificationRequest.objects.filter(
        user=user, status=VerificationRequest.Status.APPROVED, starts_at__lte=now, ends_at__gt=now
    ).exists()


def open_request(user) -> VerificationRequest | None:
    return VerificationRequest.objects.filter(
        user=user,
        status__in=[VerificationRequest.Status.AWAITING_PAYMENT, VerificationRequest.Status.PENDING],
    ).select_related("payment").first()


def start_verification_request(user) -> Payment:
    """Crée la demande (ou reprend celle qui attend son paiement) et renvoie le paiement à régler."""
    existing = open_request(user)
    if existing is not None:
        if existing.status == VerificationRequest.Status.PENDING:
            raise OptionError("Ta demande de badge Vérifié est déjà en cours de vérification par l'équipe.")
        if existing.payment and existing.payment.is_pending:
            return existing.payment
        # Paiement précédent échoué ou annulé : on repart sur un nouveau paiement.
        existing.status = VerificationRequest.Status.CANCELLED
        existing.save(update_fields=["status"])
    platform = PlatformSettings.load()
    with transaction.atomic():
        request = VerificationRequest.objects.create(user=user)
        payment = create_payment(
            payer=user,
            purpose=Payment.Purpose.VERIFICATION,
            amount=platform.verified_price,
            description=f"Badge Vérifié MITRUN · {platform.month_days} jours",
            target=request,
            return_url=reverse("finance:pro_options"),
        )
        request.payment = payment
        request.save(update_fields=["payment"])
    return payment


def mark_verification_paid(payment: Payment) -> None:
    request = VerificationRequest.objects.filter(payment=payment).first()
    if request is None or request.status != VerificationRequest.Status.AWAITING_PAYMENT:
        return
    request.status = VerificationRequest.Status.PENDING
    request.paid_at = payment.paid_at
    request.save(update_fields=["status", "paid_at"])
    notify_staff(
        Notification.Kind.VERIFICATION_REQUEST,
        f"Badge Vérifié à contrôler : @{payment.payer.username}",
        "Le paiement est reçu. Contrôle le profil puis accorde ou refuse le badge (remboursement automatique).",
        url=reverse("finance:certifications"),
    )


def cancel_unpaid_verification(payment: Payment) -> None:
    VerificationRequest.objects.filter(
        payment=payment, status=VerificationRequest.Status.AWAITING_PAYMENT
    ).update(status=VerificationRequest.Status.CANCELLED)


@transaction.atomic
def approve_verification(request: VerificationRequest, reviewer, message: str = "", http_request=None):
    request = VerificationRequest.objects.select_for_update().get(pk=request.pk)
    if request.status != VerificationRequest.Status.PENDING:
        raise OptionError("Cette demande n'est pas en attente de vérification.")
    platform = PlatformSettings.load()
    now = timezone.now()
    current_end = verified_until(request.user)
    request.starts_at = max(now, current_end) if current_end else now
    request.ends_at = request.starts_at + _month(platform)
    request.status = VerificationRequest.Status.APPROVED
    request.reviewed_by = reviewer
    request.reviewed_at = now
    request.decision_message = message.strip()
    request.save()
    audit(AuditLog.Action.VERIFICATION_DECISION, request=http_request, actor=reviewer, target=request, decision="approved")
    notify(
        request.user,
        Notification.Kind.VERIFIED_APPROVED,
        "Badge Vérifié accordé !",
        f"Ton badge est actif jusqu'au {timezone.localtime(request.ends_at):%d/%m/%Y}. "
        "Il s'affiche sur ton profil et rassure tes futurs clients.",
        url=reverse("finance:pro_options"),
    )
    return request


@transaction.atomic
def reject_verification(request: VerificationRequest, reviewer, reason: str, http_request=None):
    reason = (reason or "").strip()
    if not reason:
        raise OptionError("Indiquez le motif du refus : il sera envoyé au pro.")
    request = VerificationRequest.objects.select_for_update().get(pk=request.pk)
    if request.status != VerificationRequest.Status.PENDING:
        raise OptionError("Cette demande n'est pas en attente de vérification.")
    request.status = VerificationRequest.Status.REJECTED
    request.reviewed_by = reviewer
    request.reviewed_at = timezone.now()
    request.decision_message = reason
    request.save()
    try:
        refund_payment(request.payment, f"Badge Vérifié refusé : {reason}", request=http_request, actor=reviewer)
    except PaymentError as error:
        raise OptionError(str(error)) from error
    audit(AuditLog.Action.VERIFICATION_DECISION, request=http_request, actor=reviewer, target=request, decision="rejected")
    notify(
        request.user,
        Notification.Kind.VERIFIED_REJECTED,
        "Badge Vérifié refusé : tu es remboursé",
        f"Motif : {reason}\n\nLe montant de {request.payment.amount:.0f} XAF t'a été remboursé.",
        url=reverse("finance:pro_options"),
    )
    return request
