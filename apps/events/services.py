"""
Événements (cahier des charges 9.1) :
- seuls les événements publiés et à venir acceptent des inscriptions, dans la limite des places ;
- inscription gratuite : confirmée tout de suite ; payante : confirmée au paiement,
  la place est retenue 30 minutes ;
- le membre annule gratuitement jusqu'à 24 h avant le début (remboursement automatique) ;
- l'organisateur peut retirer une inscription (remboursée) ou annuler l'événement :
  tous les inscrits sont remboursés et prévenus ;
- un événement publié dont la date est passée devient « terminé ».
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment
from apps.payments.services import PaymentError, complete_payment, create_payment, refund_payment

from .models import EventRegistration, FeaturedEvent, SportEvent

UNPAID_HOLD = timedelta(minutes=30)
FREE_CANCELLATION_HOURS = 24
ORGANIZER = "organizer"

Status = EventRegistration.Status


class EventError(Exception):
    pass


def holding_filter(now=None) -> Q:
    """Inscriptions qui occupent une place : confirmées, ou en attente de paiement depuis moins de 30 minutes."""
    now = now or timezone.now()
    return Q(status=Status.CONFIRMED) | Q(status=Status.PENDING, created_at__gte=now - UNPAID_HOLD)


def taken_places(event: SportEvent) -> int:
    return event.registrations.filter(holding_filter()).count()


def places_left(event: SportEvent) -> int:
    return max(0, event.capacity - taken_places(event))


def public_events():
    """Événements publiés d'organisateurs actifs, avec le nombre d'inscrits."""
    now = timezone.now()
    return (
        SportEvent.objects.filter(status=SportEvent.Status.PUBLISHED, organizer__is_active=True)
        .select_related("organizer", "organizer__profile")
        .annotate(
            taken=Count(
                "registrations",
                filter=Q(registrations__status=Status.CONFIRMED)
                | Q(registrations__status=Status.PENDING, registrations__created_at__gte=now - UNPAID_HOLD),
                distinct=True,
            )
        )
    )


def upcoming_events():
    return public_events().filter(starts_at__gt=timezone.now()).order_by("starts_at")


# --- Section « Événements » de l'accueil ---------------------------------------------------------


def home_events(limit: int = FeaturedEvent.SLOTS) -> list[SportEvent]:
    """
    Les cartes de l'accueil (4 au plus, jamais deux fois le même événement), dans cet ordre :
    1. les mises en avant de l'équipe dont la période d'affichage est en cours (par priorité) ;
    2. les événements des organisateurs qui ont un Booster actif (les plus proches d'abord) ;
    3. les autres événements à venir, les plus proches d'abord.
    Seuls les événements publiés, à venir et d'un organisateur actif sont retenus : un événement
    terminé, annulé, en brouillon ou désactivé ne s'affiche jamais. Chaque événement reçoit
    `home_source` (manual, boosted ou upcoming).
    """
    from apps.finance.models import BoostSubscription

    now = timezone.now()
    eligible = upcoming_events().annotate(
        is_boosted=Exists(
            BoostSubscription.objects.filter(user=OuterRef("organizer"), is_cancelled=False, starts_at__lte=now, ends_at__gt=now)
        )
    )
    eligible_ids = SportEvent.objects.filter(
        status=SportEvent.Status.PUBLISHED, organizer__is_active=True, starts_at__gt=now
    ).values("pk")

    chosen: dict[int, str] = {}
    manual = FeaturedEvent.objects.running(now).filter(event__in=eligible_ids).order_by("position", "starts_at", "pk")
    for event_id in manual.values_list("event_id", flat=True):
        if len(chosen) < limit:
            chosen.setdefault(event_id, "manual")
    for source, queryset in (("boosted", eligible.filter(is_boosted=True)), ("upcoming", eligible)):
        missing = limit - len(chosen)
        if missing <= 0:
            break
        for event_id in queryset.exclude(pk__in=list(chosen)).order_by("starts_at", "pk").values_list("pk", flat=True)[:missing]:
            chosen[event_id] = source

    events = {event.pk: event for event in eligible.filter(pk__in=list(chosen))}
    result = []
    for event_id, source in chosen.items():
        event = events.get(event_id)
        if event is not None:
            event.home_source = source
            result.append(event)
    return result


def _when(event: SportEvent) -> str:
    return date_format(timezone.localtime(event.starts_at), "l j F à G\\hi")


# --- Entretien ----------------------------------------------------------------------------------------


def release_expired_holds() -> int:
    """Inscriptions non payées après 30 minutes : annulées, la place est libérée."""
    count = 0
    expired = EventRegistration.objects.filter(status=Status.PENDING, created_at__lt=timezone.now() - UNPAID_HOLD)
    for registration in expired.select_related("payment"):
        with transaction.atomic():
            updated = EventRegistration.objects.filter(pk=registration.pk, status=Status.PENDING).update(
                status=Status.CANCELLED, cancelled_by=EventRegistration.CancelledBy.SYSTEM, cancelled_at=timezone.now()
            )
            if updated and registration.payment and registration.payment.is_pending:
                complete_payment(registration.payment, "cancel")
            count += updated
    return count


def finish_past_events() -> int:
    now = timezone.now()
    return SportEvent.objects.filter(status=SportEvent.Status.PUBLISHED).filter(
        Q(ends_at__lte=now) | Q(ends_at__isnull=True, starts_at__lte=now - timedelta(hours=6))
    ).update(status=SportEvent.Status.FINISHED)


# --- Inscriptions -------------------------------------------------------------------------------------------


@transaction.atomic
def register(event: SportEvent, member) -> EventRegistration:
    event = SportEvent.objects.select_for_update().select_related("organizer").get(pk=event.pk)
    if member.pk == event.organizer_id:
        raise EventError("Tu organises cet événement : tu n'as pas besoin de t'y inscrire.")
    if not event.is_published or not event.organizer.is_active:
        raise EventError("Les inscriptions à cet événement ne sont pas ouvertes.")
    if not event.is_upcoming:
        raise EventError("Cet événement a déjà commencé.")
    existing = EventRegistration.objects.filter(event=event, member=member).filter(holding_filter()).first()
    if existing is not None:
        raise EventError("Tu es déjà inscrit à cet événement." if existing.status == Status.CONFIRMED else "Ton inscription attend son paiement.")
    # Une ancienne inscription non payée et expirée ne bloque pas une nouvelle tentative.
    EventRegistration.objects.filter(event=event, member=member, status=Status.PENDING).update(
        status=Status.CANCELLED, cancelled_by=EventRegistration.CancelledBy.SYSTEM, cancelled_at=timezone.now()
    )
    if places_left(event) <= 0:
        raise EventError("Complet : il n'y a plus de place pour cet événement.")

    registration = EventRegistration.objects.create(event=event, member=member, price=event.price)
    if event.is_free:
        _confirm(registration)
        return registration
    try:
        payment = create_payment(
            payer=member,
            purpose=Payment.Purpose.EVENT,
            amount=event.price,
            description=f"Inscription · {event.title}",
            beneficiary=event.organizer,
            activity=ORGANIZER,
            target=registration,
            return_url=event.get_absolute_url(),
        )
    except PaymentError as error:
        raise EventError(str(error)) from error
    registration.payment = payment
    registration.save(update_fields=["payment"])
    return registration


def _confirm(registration: EventRegistration) -> None:
    registration.status = Status.CONFIRMED
    registration.confirmed_at = timezone.now()
    registration.save(update_fields=["status", "confirmed_at"])
    event = registration.event
    notify(
        registration.member,
        Notification.Kind.EVENT_CONFIRMED,
        f"Inscription confirmée : {event.title}",
        f"Rendez-vous {_when(event)}, {event.venue}, {event.city}.",
        url=event.get_absolute_url(),
    )
    notify(
        event.organizer,
        Notification.Kind.EVENT_REGISTERED,
        f"Nouvel inscrit : {event.title}",
        f"@{registration.member.username} s'est inscrit.",
        url=reverse("events:registrations", args=[event.pk]),
    )


def _registration_for(payment: Payment) -> EventRegistration | None:
    return (
        EventRegistration.objects.select_for_update()
        .select_related("event", "event__organizer", "member")
        .filter(pk=payment.object_id, payment__isnull=False)
        .first()
        if payment.purpose == Payment.Purpose.EVENT
        else None
    )


def on_payment_success(payment: Payment) -> None:
    registration = _registration_for(payment)
    if registration is None:
        return
    if registration.status != Status.PENDING or registration.event.status != SportEvent.Status.PUBLISHED:
        # Place libérée ou événement annulé entre-temps : remboursement automatique.
        refund_payment(payment, "Inscription expirée ou événement annulé : remboursement automatique.")
        return
    registration.payment = payment
    registration.save(update_fields=["payment"])
    _confirm(registration)


def on_payment_cancel(payment: Payment) -> None:
    EventRegistration.objects.filter(pk=payment.object_id, status=Status.PENDING, payment=payment).update(
        status=Status.CANCELLED, cancelled_by=EventRegistration.CancelledBy.MEMBER, cancelled_at=timezone.now()
    )


def on_payment_refund(payment: Payment) -> None:
    EventRegistration.objects.filter(pk=payment.object_id, payment=payment).exclude(status=Status.REFUNDED).update(
        status=Status.REFUNDED, cancelled_at=timezone.now()
    )


def _close(registration: EventRegistration, by: str, reason: str, actor) -> None:
    """Annule une inscription ; rembourse si elle était payée."""
    paid = registration.payment and registration.payment.status == Payment.Status.SUCCEEDED
    registration.status = Status.REFUNDED if paid else Status.CANCELLED
    registration.cancelled_by = by
    registration.cancelled_at = timezone.now()
    registration.save(update_fields=["status", "cancelled_by", "cancelled_at"])
    if paid:
        refund_payment(registration.payment, reason, actor=actor)
    elif registration.payment and registration.payment.is_pending:
        complete_payment(registration.payment, "cancel")


@transaction.atomic
def cancel_by_member(registration: EventRegistration, member) -> EventRegistration:
    registration = EventRegistration.objects.select_for_update().select_related("event", "event__organizer", "payment").get(pk=registration.pk)
    if registration.member_id != member.pk:
        raise EventError("Cette inscription n'est pas la tienne.")
    if not registration.is_active:
        raise EventError("Cette inscription est déjà annulée.")
    event = registration.event
    hours_left = (event.starts_at - timezone.now()).total_seconds() / 3600
    if registration.status == Status.CONFIRMED and hours_left < FREE_CANCELLATION_HOURS:
        raise EventError("Moins de 24 h avant le début : contacte l'organisateur pour annuler.")
    _close(registration, EventRegistration.CancelledBy.MEMBER, f"Désinscription : {event.title}", member)
    if registration.confirmed_at:
        notify(
            event.organizer,
            Notification.Kind.EVENT_CANCELLED,
            f"Désinscription : {event.title}",
            f"@{member.username} s'est désinscrit ; une place se libère.",
            url=reverse("events:registrations", args=[event.pk]),
        )
    return registration


@transaction.atomic
def cancel_by_organizer(registration: EventRegistration, organizer) -> EventRegistration:
    registration = EventRegistration.objects.select_for_update().select_related("event", "member", "payment").get(pk=registration.pk)
    if registration.event.organizer_id != organizer.pk:
        raise EventError("Cet événement n'est pas le tien.")
    if not registration.is_active:
        raise EventError("Cette inscription est déjà annulée.")
    _close(registration, EventRegistration.CancelledBy.ORGANIZER, f"Inscription retirée par l'organisateur : {registration.event.title}", organizer)
    notify(
        registration.member,
        Notification.Kind.EVENT_CANCELLED,
        f"Inscription retirée : {registration.event.title}",
        "L'organisateur a retiré ton inscription." + (" Tu es remboursé intégralement." if registration.status == Status.REFUNDED else ""),
        url=registration.event.get_absolute_url(),
    )
    return registration


# --- Cycle de vie de l'événement ----------------------------------------------------------------------------


@transaction.atomic
def publish(event: SportEvent, organizer) -> SportEvent:
    event = SportEvent.objects.select_for_update().get(pk=event.pk)
    if event.organizer_id != organizer.pk:
        raise EventError("Cet événement n'est pas le tien.")
    if event.status != SportEvent.Status.DRAFT:
        raise EventError("Seul un brouillon peut être publié.")
    if not event.is_upcoming:
        raise EventError("La date de l'événement est passée : modifie-la avant de publier.")
    event.status = SportEvent.Status.PUBLISHED
    event.save(update_fields=["status", "updated_at"])
    return event


@transaction.atomic
def cancel_event(event: SportEvent, organizer, reason: str) -> int:
    """Annule l'événement : chaque inscrit est remboursé (si payé) et prévenu. Renvoie le nombre d'inscrits touchés."""
    event = SportEvent.objects.select_for_update().get(pk=event.pk)
    if event.organizer_id != organizer.pk and not organizer.is_staff:
        raise EventError("Cet événement n'est pas le tien.")
    if event.status in (SportEvent.Status.CANCELLED, SportEvent.Status.FINISHED):
        raise EventError("Cet événement est déjà clos.")
    reason = reason.strip()
    if event.status == SportEvent.Status.PUBLISHED and not reason:
        raise EventError("Indique le motif de l'annulation : il est envoyé aux inscrits.")
    event.status = SportEvent.Status.CANCELLED
    event.cancel_reason = reason[:255]
    event.save(update_fields=["status", "cancel_reason", "updated_at"])
    touched = 0
    for registration in event.registrations.filter(status__in=(Status.PENDING, Status.CONFIRMED)).select_related("member", "payment"):
        _close(registration, EventRegistration.CancelledBy.ORGANIZER, f"Événement annulé : {event.title}", organizer)
        notify(
            registration.member,
            Notification.Kind.EVENT_CANCELLED,
            f"Événement annulé : {event.title}",
            f"Motif : {reason}." + (" Tu es remboursé intégralement." if registration.status == Status.REFUNDED else ""),
            url=event.get_absolute_url(),
        )
        touched += 1
    return touched
