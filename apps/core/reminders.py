"""
Rappels automatiques (cahier des charges 9.3, RG18). Chacun n'est envoyé qu'une fois :
- la veille d'une réservation confirmée (moins de 24 h avant) ;
- la veille d'un événement (inscription confirmée) ;
- 3 jours avant la fin d'un abonnement, d'un Booster ou d'un badge Vérifié
  (sauf s'il a déjà été renouvelé : on se fonde sur la date de fin réelle).

Déclenchés à la navigation (au plus toutes les 10 minutes par membre, voir
ReminderMiddleware) et par la commande planifiable « python manage.py mitrun_rappels ».
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import ReminderLog
from .navigation import optional_reverse

EVE = timedelta(hours=24)
ENDING_SOON = timedelta(days=3)
NAVIGATION_INTERVAL = 600  # secondes


def _local(moment, pattern="l j F à G\\hi") -> str:
    return date_format(timezone.localtime(moment), pattern)


def _send(user, kind: str, key: str, title: str, message: str, url: str) -> bool:
    """Enregistre le rappel puis notifie ; ne fait rien s'il a déjà été envoyé."""
    try:
        with transaction.atomic():
            ReminderLog.objects.create(user=user, kind=kind, object_key=key)
    except IntegrityError:
        return False
    notify(user, Notification.Kind.REMINDER, title, message, url=url)
    return True


def _bookings(now, user=None) -> int:
    try:
        from apps.bookings.models import Booking
    except ImportError:
        return 0
    bookings = Booking.objects.filter(status=Booking.Status.CONFIRMED, start_at__gt=now, start_at__lte=now + EVE).select_related(
        "facility", "client"
    )
    if user is not None:
        bookings = bookings.filter(client=user)
    sent = 0
    for booking in bookings:
        sent += _send(
            booking.client,
            ReminderLog.Kind.BOOKING,
            f"booking:{booking.pk}",
            f"Demain : {booking.facility.name}",
            f"Ta réservation commence {_local(booking.start_at)}, {booking.facility.address}, {booking.facility.city}.",
            optional_reverse("bookings:mine") or "",
        )
    return sent


def _events(now, user=None) -> int:
    try:
        from apps.events.models import EventRegistration, SportEvent
    except ImportError:
        return 0
    registrations = EventRegistration.objects.filter(
        status=EventRegistration.Status.CONFIRMED,
        event__status=SportEvent.Status.PUBLISHED,
        event__starts_at__gt=now,
        event__starts_at__lte=now + EVE,
    ).select_related("event", "member")
    if user is not None:
        registrations = registrations.filter(member=user)
    sent = 0
    for registration in registrations:
        event = registration.event
        sent += _send(
            registration.member,
            ReminderLog.Kind.EVENT,
            f"event:{registration.pk}",
            f"Demain : {event.title}",
            f"Rendez-vous {_local(event.starts_at)}, {event.venue}, {event.city}.",
            event.get_absolute_url(),
        )
    return sent


def _subscriptions(now, user=None) -> int:
    try:
        from apps.offers.models import OfferPurchase
    except ImportError:
        return 0
    purchases = OfferPurchase.objects.filter(status=OfferPurchase.Status.ACTIVE, ends_at__gt=now)
    if user is not None:
        purchases = purchases.filter(member=user)
    # Date de fin réelle par membre et par offre (un renouvellement repousse la fin).
    last_end = purchases.values("member", "offer").annotate(end=Max("ends_at")).filter(end__lte=now + ENDING_SOON)
    sent = 0
    for row in last_end:
        purchase = (
            OfferPurchase.objects.filter(member_id=row["member"], offer_id=row["offer"], ends_at=row["end"])
            .select_related("member", "offer")
            .first()
        )
        if purchase is None:
            continue
        sent += _send(
            purchase.member,
            ReminderLog.Kind.SUBSCRIPTION,
            f"subscription:{purchase.offer_id}:{row['end']:%Y%m%d%H%M}",
            f"Ton abonnement se termine bientôt : {purchase.title}",
            f"Il prend fin le {_local(row['end'], 'j F')}. Renouvelle-le pour ne pas perdre ton rythme.",
            purchase.offer.get_absolute_url(),
        )
    return sent


def _pro_options(now, user=None) -> int:
    from apps.finance.models import BoostSubscription, VerificationRequest

    User = get_user_model()

    sent = 0
    boosts = BoostSubscription.objects.filter(is_cancelled=False, ends_at__gt=now)
    if user is not None:
        boosts = boosts.filter(user=user)
    for row in boosts.values("user").annotate(end=Max("ends_at")).filter(end__lte=now + ENDING_SOON):
        owner = User.objects.get(pk=row["user"])
        sent += _send(
            owner,
            ReminderLog.Kind.BOOSTER,
            f"booster:{row['end']:%Y%m%d%H%M}",
            "Ton Booster se termine dans moins de 3 jours",
            f"Fin le {_local(row['end'], 'j F')}. Renouvelle-le pour rester en tête des résultats.",
            reverse("finance:pro_options"),
        )
    badges = VerificationRequest.objects.filter(status=VerificationRequest.Status.APPROVED, ends_at__gt=now)
    if user is not None:
        badges = badges.filter(user=user)
    for row in badges.values("user").annotate(end=Max("ends_at")).filter(end__lte=now + ENDING_SOON):
        owner = User.objects.get(pk=row["user"])
        sent += _send(
            owner,
            ReminderLog.Kind.VERIFIED,
            f"verified:{row['end']:%Y%m%d%H%M}",
            "Ton badge Vérifié expire dans moins de 3 jours",
            f"Fin le {_local(row['end'], 'j F')}. Renouvelle-le pour garder la mention Vérifié.",
            reverse("finance:pro_options"),
        )
    return sent


def send_due_reminders(user=None) -> dict:
    """Envoie les rappels dus (de tous les membres, ou d'un seul). Renvoie le détail par type."""
    now = timezone.now()
    return {
        "réservations": _bookings(now, user),
        "événements": _events(now, user),
        "abonnements": _subscriptions(now, user),
        "Booster et Vérifié": _pro_options(now, user),
    }


def maybe_send_for(user) -> bool:
    """Déclenchement à la navigation : au plus une fois toutes les 10 minutes par membre."""
    if not cache.add(f"reminders:user:{user.pk}", "1", NAVIGATION_INTERVAL):
        return False
    send_due_reminders(user)
    return True
