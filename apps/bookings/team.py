"""
Cotisation d'équipe (paiement collectif d'une réservation).

Règles, toutes appliquées ici, côté serveur :
- le capitaine réserve un créneau, choisit le nombre de participants et une date
  limite ; le créneau reste bloqué jusqu'à cette date ;
- chaque part est un paiement MITRUN ordinaire (objet « Cotisation d'équipe ») :
  écriture au grand livre, reçu numéroté avec QR code, remboursement possible ;
- une part en cours de paiement est réservée 15 minutes : on ne peut jamais
  dépasser le montant total, même si plusieurs joueurs paient en même temps ;
- un paiement qui aboutirait après la clôture ou au-delà du total est remboursé
  automatiquement (aucun trop-perçu) ;
- quand la somme est réunie, la réservation est réglée et le gestionnaire la
  confirme comme d'habitude ; à l'échéance sans la somme, tout le monde est
  remboursé et le créneau est libéré.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone

from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment
from apps.payments.services import PaymentError, complete_payment, create_payment, refund_payment

from .models import Booking, TeamCollection

MIN_PARTICIPANTS = 2
MAX_PARTICIPANTS = 30
DEADLINE_CHOICES = (2, 6, 12, 24, 48)  # heures
DEFAULT_DEADLINE = 24
# La collecte se termine au plus tard 1 h avant le créneau ; il faut donc au moins 3 h devant soi.
END_BEFORE_START = timedelta(hours=1)
MIN_LEAD = timedelta(hours=3)
PENDING_HOLD = timedelta(minutes=15)
MAX_OPEN_PER_CAPTAIN = 2


class TeamError(Exception):
    pass


def deadline_for(start_at, hours: int, now=None):
    now = now or timezone.now()
    if hours not in DEADLINE_CHOICES:
        hours = DEFAULT_DEADLINE
    if start_at - now < MIN_LEAD:
        raise TeamError("Créneau trop proche pour une cotisation : paie seul ou choisis un créneau au moins 3 h plus tard.")
    return min(now + timedelta(hours=hours), start_at - END_BEFORE_START)


def check_captain(captain) -> None:
    open_count = TeamCollection.objects.filter(
        captain=captain, status=TeamCollection.Status.OPEN, deadline__gt=timezone.now()
    ).count()
    if open_count >= MAX_OPEN_PER_CAPTAIN:
        raise TeamError(f"Tu as déjà {open_count} cotisations en cours : termine-les avant d'en lancer une autre.")


def start(booking: Booking, captain, participants: int, deadline_hours: int) -> TeamCollection:
    """Crée la cotisation d'une réservation qui vient d'être créée (dans sa transaction)."""
    if not MIN_PARTICIPANTS <= participants <= MAX_PARTICIPANTS:
        raise TeamError(f"Une cotisation réunit entre {MIN_PARTICIPANTS} et {MAX_PARTICIPANTS} participants.")
    collection = TeamCollection.objects.create(
        booking=booking,
        captain=captain,
        participants=participants,
        deadline=deadline_for(booking.start_at, deadline_hours),
    )
    audit(AuditLog.Action.CREATE, actor=captain, target=collection,
          message=f"Cotisation lancée · {booking.price} XAF · {participants} participants")
    return collection


# --- État -----------------------------------------------------------------------------------------


def _amount(queryset) -> Decimal:
    return queryset.aggregate(total=Sum("amount"))["total"] or Decimal(0)


def state(collection: TeamCollection, user=None, now=None) -> dict:
    """Chiffres de la cotisation, calculés depuis les paiements réels."""
    now = now or timezone.now()
    payments = collection.contributions()
    paid = payments.filter(status=Payment.Status.SUCCEEDED)
    reserved = payments.filter(status=Payment.Status.PENDING, created_at__gte=now - PENDING_HOLD)
    total = Decimal(collection.total)
    collected = _amount(paid)
    held = _amount(reserved)
    remaining = max(total - collected, Decimal(0))
    available = max(total - collected - held, Decimal(0))
    contributors = [
        {"user": payment.payer, "amount": payment.amount, "at": payment.paid_at}
        for payment in paid.select_related("payer", "payer__profile")
    ]
    mine = None
    if user is not None and user.is_authenticated:
        mine = {
            "paid": [p for p in payments.select_related("receipt") if p.payer_id == user.pk and p.status == Payment.Status.SUCCEEDED],
            "pending": payments.filter(payer=user, status=Payment.Status.PENDING, created_at__gte=now - PENDING_HOLD).first(),
            "refunded": payments.filter(payer=user, status=Payment.Status.REFUNDED).exists(),
        }
    return {
        "total": total,
        "collected": collected,
        "held": held,
        "remaining": remaining,
        "available": available,
        "percent": int(collected * 100 / total) if total else 0,
        "paid_count": len(contributors),
        "contributors": contributors,
        "next_share": min(Decimal(collection.share), available),
        "mine": mine,
    }


# --- Payer sa part --------------------------------------------------------------------------------


@transaction.atomic
def contribute(collection: TeamCollection, user, *, cover_rest: bool = False) -> Payment:
    """Crée (ou reprend) le paiement de la part de ``user`` et le renvoie."""
    collection = TeamCollection.objects.select_for_update().select_related("booking__facility__manager").get(pk=collection.pk)
    expire_if_due(collection)
    if collection.status != TeamCollection.Status.OPEN:
        raise TeamError("Cette cotisation est terminée : il n'est plus possible de payer.")
    booking = collection.booking
    if user.pk == booking.facility.manager_id:
        raise TeamError("Le gestionnaire de l'espace ne peut pas participer à la cotisation.")
    now = timezone.now()
    payments = collection.contributions()
    pending = payments.filter(payer=user, status=Payment.Status.PENDING, created_at__gte=now - PENDING_HOLD).first()
    if pending is not None:
        return pending  # reprendre le paiement déjà commencé : jamais deux parts réservées à la fois
    if cover_rest and user.pk != collection.captain_id:
        raise TeamError("Seul le capitaine peut payer le reste.")
    if not cover_rest and payments.filter(payer=user, status=Payment.Status.SUCCEEDED).exists():
        raise TeamError("Tu as déjà payé ta part. Merci !")
    figures = state(collection, now=now)
    if figures["remaining"] <= 0:
        raise TeamError("Le montant est déjà atteint : plus aucun paiement n'est accepté.")
    if figures["available"] <= 0:
        raise TeamError("Les dernières parts sont en cours de paiement. Réessaie dans quelques minutes.")
    amount = figures["available"] if cover_rest else figures["next_share"]
    try:
        return create_payment(
            payer=user,
            purpose=Payment.Purpose.TEAM,
            amount=amount,
            description=f"Cotisation d'équipe · {booking.facility.name} · {_slot(booking)}",
            beneficiary=booking.facility.manager,
            activity="facility_manager",
            target=collection,
            franchise_object_id=booking.facility_id,
            return_url=collection.get_absolute_url(),
        )
    except PaymentError as error:
        raise TeamError(str(error)) from error


def _slot(booking: Booking) -> str:
    start = timezone.localtime(booking.start_at)
    end = timezone.localtime(booking.end_at)
    return f"{start:%d/%m/%Y} de {start:%H} h à {end:%H} h"


def on_payment_success(payment: Payment) -> None:
    """Part payée (appelé une seule fois, dans la transaction du paiement)."""
    collection = TeamCollection.objects.select_for_update().select_related(
        "booking__facility__manager", "captain"
    ).filter(pk=payment.object_id).first()
    if collection is None:
        return
    booking = collection.booking
    before = _amount(collection.contributions().filter(status=Payment.Status.SUCCEEDED).exclude(pk=payment.pk))
    total = Decimal(collection.total)
    late = collection.status != TeamCollection.Status.OPEN or collection.deadline <= timezone.now()
    if late or booking.status != Booking.Status.PENDING or before + payment.amount > total:
        # Trop tard ou au-delà du total : jamais de trop-perçu, remboursement immédiat.
        refund_payment(payment, "Cotisation déjà complète ou clôturée : remboursement automatique.")
        return
    collected = before + payment.amount
    url = collection.get_absolute_url()
    if payment.payer_id != collection.captain_id:
        notify(
            collection.captain,
            Notification.Kind.TEAM_CONTRIBUTION,
            f"@{payment.payer.username} a payé sa part : {payment.amount:.0f} XAF",
            f"{booking.facility.name} · {collected:.0f} / {total:.0f} XAF réunis.",
            url=url,
        )
    if collected < total:
        return
    now = timezone.now()
    collection.status = TeamCollection.Status.COMPLETED
    collection.completed_at = now
    collection.save(update_fields=["status", "completed_at"])
    booking.paid_at = now
    booking.save(update_fields=["paid_at"])
    audit(AuditLog.Action.PAYMENT, actor=collection.captain, target=collection, message=f"Cotisation complète · {total} XAF")
    # Le créneau est réglé : le gestionnaire le confirme comme une réservation payée d'un seul coup.
    notify(
        booking.facility.manager,
        Notification.Kind.BOOKING_CREATED,
        f"Nouvelle réservation à confirmer : {booking.facility.name}",
        f"@{booking.client.username} · {_slot(booking)} · {total:.0f} XAF payés par cotisation d'équipe.",
        url=reverse("bookings:received"),
    )
    for user in {c["user"] for c in state(collection)["contributors"]} | {collection.captain}:
        notify(
            user,
            Notification.Kind.TEAM_COMPLETED,
            f"Cotisation complète : {booking.facility.name}",
            f"{_slot(booking)} · {total:.0f} XAF réunis. Le gestionnaire va confirmer la réservation.",
            url=url,
        )


# --- Clôture : échéance, annulation, refus ----------------------------------------------------


def refund_all(collection: TeamCollection, reason: str, actor=None) -> int:
    """Rembourse chaque part payée et abandonne les paiements en cours. Renvoie le nombre de remboursements."""
    refunded = 0
    for payment in collection.contributions().filter(status__in=(Payment.Status.SUCCEEDED, Payment.Status.PENDING)):
        if payment.status == Payment.Status.SUCCEEDED:
            refund_payment(payment, reason, actor=actor)
            refunded += 1
        else:
            complete_payment(payment, "cancel")
    return refunded


def _close(collection: TeamCollection, status: str, reason: str, actor=None) -> int:
    collection.status = status
    collection.closed_at = timezone.now()
    collection.save(update_fields=["status", "closed_at"])
    refunded = refund_all(collection, reason, actor=actor)
    booking = collection.booking
    if booking.status == Booking.Status.PENDING and booking.paid_at is None:
        booking.status = Booking.Status.CANCELLED
        booking.cancelled_by = Booking.CancelledBy.CLIENT if status == TeamCollection.Status.CANCELLED else Booking.CancelledBy.SYSTEM
        booking.cancelled_at = timezone.now()
        booking.save(update_fields=["status", "cancelled_by", "cancelled_at"])
    audit(AuditLog.Action.UPDATE, actor=actor or collection.captain, target=collection,
          message=f"Cotisation {collection.get_status_display().lower()} · {refunded} remboursement(s)")
    notify(
        collection.captain,
        Notification.Kind.TEAM_CLOSED,
        f"Cotisation {collection.get_status_display().lower()} : {booking.facility.name}",
        f"{reason} Le créneau est libéré" + (f" et {refunded} participant(s) remboursé(s)." if refunded else "."),
        url=collection.get_absolute_url(),
    )
    return refunded


def expire_if_due(collection: TeamCollection) -> bool:
    """À appeler sur une cotisation verrouillée. Clôture et rembourse si l'échéance est passée."""
    if collection.status != TeamCollection.Status.OPEN or collection.deadline > timezone.now():
        return False
    _close(collection, TeamCollection.Status.EXPIRED, "La somme n'a pas été réunie avant la date limite.")
    return True


def expire_due() -> int:
    """Clôture toutes les cotisations échues (appelé avec la libération des créneaux non payés)."""
    count = 0
    for pk in TeamCollection.objects.filter(status=TeamCollection.Status.OPEN, deadline__lte=timezone.now()).values_list("pk", flat=True):
        with transaction.atomic():
            collection = TeamCollection.objects.select_for_update().select_related("booking__facility", "captain").get(pk=pk)
            count += expire_if_due(collection)
    return count


@transaction.atomic
def cancel(collection: TeamCollection, user) -> int:
    collection = TeamCollection.objects.select_for_update().select_related("booking__facility", "captain").get(pk=collection.pk)
    if user.pk != collection.captain_id:
        raise TeamError("Seul le capitaine peut annuler la cotisation.")
    if expire_if_due(collection) or collection.status != TeamCollection.Status.OPEN:
        raise TeamError("Cette cotisation est déjà terminée.")
    return _close(collection, TeamCollection.Status.CANCELLED, "Le capitaine a annulé la cotisation.", actor=user)


def refund_completed(booking: Booking, reason: str, actor) -> bool:
    """Réservation réglée par cotisation puis refusée ou annulée : chaque participant est remboursé."""
    collection = getattr(booking, "collection", None)
    if collection is None:
        return False
    collection = TeamCollection.objects.select_for_update().get(pk=collection.pk)
    if collection.status == TeamCollection.Status.OPEN:
        collection.status = TeamCollection.Status.CANCELLED
        collection.closed_at = timezone.now()
        collection.save(update_fields=["status", "closed_at"])
    return refund_all(collection, reason, actor=actor) > 0
