"""
Offres et souscriptions (cahier des charges 6.4, RG10) :
- prix minimum 100 XAF, offre proposée ou retirée en un clic ;
- un pro ne souscrit pas à sa propre offre ;
- au paiement, la souscription s'active automatiquement (dates, séances
  restantes) et le pro est notifié ;
- un renouvellement s'ajoute à la suite de la souscription en cours.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Exists, Max, OuterRef, Q
from django.urls import reverse
from django.utils import timezone

from apps.finance.models import BoostSubscription
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment
from apps.payments.services import PaymentError, create_payment
from apps.professional_profiles.models import CoachProfile, FacilityManagerProfile

from .models import Offer, OfferPurchase


class OfferError(Exception):
    pass


def visible_offers():
    """Offres proposées par des pros actifs dont l'activité est toujours validée."""
    coach_ok = CoachProfile.objects.filter(user=OuterRef("owner"), is_active=True)
    manager_ok = FacilityManagerProfile.objects.filter(user=OuterRef("owner"), is_active=True)
    now = timezone.now()
    boosted = BoostSubscription.objects.filter(user=OuterRef("owner"), is_cancelled=False, starts_at__lte=now, ends_at__gt=now)
    return (
        Offer.objects.filter(is_active=True, owner__is_active=True)
        .annotate(coach_ok=Exists(coach_ok), manager_ok=Exists(manager_ok), is_boosted=Exists(boosted))
        .filter(Q(activity=Offer.Activity.COACH, coach_ok=True) | Q(activity=Offer.Activity.FACILITY_MANAGER, manager_ok=True))
        .select_related("owner", "owner__profile", "facility")
    )


def expire_subscriptions() -> int:
    """Les souscriptions dont la date de fin est passée deviennent « expirées »."""
    return OfferPurchase.objects.filter(status=OfferPurchase.Status.ACTIVE, ends_at__lte=timezone.now()).update(
        status=OfferPurchase.Status.EXPIRED
    )


def active_subscribers_count(offer: Offer) -> int:
    return (
        OfferPurchase.objects.filter(offer=offer, status=OfferPurchase.Status.ACTIVE, ends_at__gt=timezone.now())
        .values("member")
        .distinct()
        .count()
    )


def annotate_subscribers(queryset):
    now = timezone.now()
    return queryset.annotate(
        active_subscribers=Count(
            "purchases__member",
            filter=Q(purchases__status=OfferPurchase.Status.ACTIVE, purchases__ends_at__gt=now),
            distinct=True,
        )
    )


@transaction.atomic
def start_subscription(offer: Offer, member) -> OfferPurchase:
    offer = Offer.objects.select_for_update().select_related("owner", "facility").get(pk=offer.pk)
    if not offer.is_active:
        raise OfferError("Cette offre n'est plus proposée.")
    if not offer.owner.is_active:
        raise OfferError("Ce pro n'est plus actif sur MITRUN.")
    if member.pk == offer.owner_id:
        raise OfferError("Vous ne pouvez pas souscrire à votre propre offre.")
    purchase = OfferPurchase.objects.create(
        offer=offer,
        member=member,
        title=offer.title,
        price=offer.price,
        sessions_total=offer.sessions if offer.kind != Offer.Kind.MONTHLY else None,
    )
    try:
        payment = create_payment(
            payer=member,
            purpose=Payment.Purpose.SUBSCRIPTION,
            amount=offer.price,
            description=f"{offer.get_kind_display()} · {offer.title}",
            beneficiary=offer.owner,
            activity=offer.activity,
            target=purchase,
            franchise_object_id=offer.facility_id,
            return_url=offer.get_absolute_url(),
        )
    except PaymentError as error:
        raise OfferError(str(error)) from error
    purchase.payment = payment
    purchase.save(update_fields=["payment"])
    return purchase


def activate(payment: Payment) -> None:
    """Appelé une seule fois au succès du paiement (registre des paiements)."""
    purchase = OfferPurchase.objects.select_related("offer", "offer__owner", "member").filter(payment=payment).first()
    if purchase is None or purchase.status != OfferPurchase.Status.PENDING:
        return
    now = timezone.now()
    current_end = OfferPurchase.objects.filter(
        offer=purchase.offer, member=purchase.member, status=OfferPurchase.Status.ACTIVE, ends_at__gt=now
    ).aggregate(end=Max("ends_at"))["end"]
    starts_at = max(now, current_end) if current_end else now
    purchase.starts_at = starts_at
    purchase.ends_at = starts_at + timedelta(days=purchase.offer.validity_days)
    purchase.sessions_remaining = purchase.sessions_total
    purchase.status = OfferPurchase.Status.ACTIVE
    purchase.activated_at = now
    purchase.save(update_fields=["starts_at", "ends_at", "sessions_remaining", "status", "activated_at"])

    notify(
        purchase.offer.owner,
        Notification.Kind.SUBSCRIPTION_NEW,
        f"Nouvelle souscription : {purchase.title}",
        f"@{purchase.member.username} a souscrit pour {purchase.price:.0f} XAF.",
        url=reverse("offers:mine"),
    )
    notify(
        purchase.member,
        Notification.Kind.SUBSCRIPTION_ACTIVATED,
        f"Abonnement activé : {purchase.title}",
        f"Valable jusqu'au {timezone.localtime(purchase.ends_at):%d/%m/%Y}"
        + (f", {purchase.sessions_remaining} séance(s) à utiliser." if purchase.sessions_remaining else "."),
        url=reverse("offers:my_subscriptions"),
    )


def cancel_pending(payment: Payment) -> None:
    OfferPurchase.objects.filter(payment=payment, status=OfferPurchase.Status.PENDING).update(
        status=OfferPurchase.Status.CANCELLED
    )


def mark_refunded(payment: Payment) -> None:
    OfferPurchase.objects.filter(payment=payment).update(status=OfferPurchase.Status.REFUNDED)


@transaction.atomic
def use_session(purchase: OfferPurchase, pro) -> OfferPurchase:
    """Le pro décompte une séance réalisée."""
    purchase = OfferPurchase.objects.select_for_update().select_related("offer", "member").get(pk=purchase.pk)
    if purchase.offer.owner_id != pro.pk:
        raise OfferError("Cette souscription ne concerne pas vos offres.")
    if not purchase.is_running:
        raise OfferError("Cette souscription n'est pas active.")
    if purchase.sessions_remaining is None:
        raise OfferError("Cet abonnement donne un accès illimité : il n'y a pas de séances à décompter.")
    if purchase.sessions_remaining <= 0:
        raise OfferError("Toutes les séances ont déjà été utilisées.")
    purchase.sessions_remaining -= 1
    if purchase.sessions_remaining == 0:
        purchase.status = OfferPurchase.Status.EXHAUSTED
    purchase.save(update_fields=["sessions_remaining", "status"])
    notify(
        purchase.member,
        Notification.Kind.SESSION_USED,
        f"Séance enregistrée : {purchase.title}",
        f"Il te reste {purchase.sessions_remaining} séance(s)." if purchase.sessions_remaining else "C'était ta dernière séance : pense à renouveler.",
        url=reverse("offers:my_subscriptions"),
    )
    return purchase


@transaction.atomic
def toggle_offer(offer: Offer, owner) -> Offer:
    """Proposer ou retirer l'offre en un clic."""
    offer = Offer.objects.select_for_update().get(pk=offer.pk)
    if offer.owner_id != owner.pk:
        raise OfferError("Cette offre n'est pas la vôtre.")
    offer.is_active = not offer.is_active
    offer.save(update_fields=["is_active", "updated_at"])
    return offer
