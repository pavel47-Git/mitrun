"""
Réservations d'espaces (cahier des charges 6.3, RG07) :
- pas de chevauchement sur un même espace ;
- prix = prix à l'heure × durée ;
- paiement simulé, puis confirmation ou refus motivé du gestionnaire ;
- annulation gratuite par le client jusqu'à 24 h avant le créneau, avec
  remboursement automatique ; ensuite, seul le gestionnaire peut annuler
  (le client est remboursé). L'autre partie est notifiée.
"""

from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.facilities.models import Facility
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment
from apps.payments.services import PaymentError, complete_payment, create_payment, refund_payment

from .models import Booking

UNPAID_HOLD = timedelta(minutes=30)
MAX_DAYS_AHEAD = 60
MAX_HOURS = 6
FREE_CANCELLATION_HOURS = 24
CALENDAR_DAYS = 21


class BookingError(Exception):
    pass


# --- Créneaux --------------------------------------------------------------------


def blocking_filter(now=None) -> Q:
    """Réservations qui occupent leur créneau : confirmées, payées, en cours de paiement (30 min)
    ou en cours de cotisation d'équipe (jusqu'à la date limite de la collecte)."""
    now = now or timezone.now()
    return (
        Q(status=Booking.Status.CONFIRMED)
        | Q(status=Booking.Status.PENDING, paid_at__isnull=False)
        | Q(status=Booking.Status.PENDING, paid_at__isnull=True, created_at__gte=now - UNPAID_HOLD)
        | Q(status=Booking.Status.PENDING, paid_at__isnull=True, collection__status="open", collection__deadline__gt=now)
    )


def slot_bounds(day: date, start_hour: int, hours: int):
    tz = timezone.get_current_timezone()
    start_at = timezone.make_aware(datetime.combine(day, time(start_hour)), tz)
    return start_at, start_at + timedelta(hours=hours)


def release_expired_holds(facility: Facility | None = None) -> int:
    """Annule les réservations non payées après 30 minutes et libère leur créneau.
    Les cotisations d'équipe échues sont clôturées (participants remboursés) ; celles
    encore ouvertes gardent leur créneau jusqu'à leur date limite."""
    from . import team

    team.expire_due()
    expired = Booking.objects.filter(
        status=Booking.Status.PENDING, paid_at__isnull=True, created_at__lt=timezone.now() - UNPAID_HOLD
    ).exclude(collection__status="open")
    if facility is not None:
        expired = expired.filter(facility=facility)
    count = 0
    for booking in expired.select_related("payment"):
        if booking.payment and booking.payment.is_pending:
            complete_payment(booking.payment, "cancel")
        Booking.objects.filter(pk=booking.pk, status=Booking.Status.PENDING).update(
            status=Booking.Status.CANCELLED, cancelled_by=Booking.CancelledBy.SYSTEM, cancelled_at=timezone.now()
        )
        count += 1
    return count


def complete_past_bookings() -> int:
    """Les réservations confirmées dont le créneau est passé deviennent « terminées »."""
    return Booking.objects.filter(status=Booking.Status.CONFIRMED, end_at__lte=timezone.now()).update(
        status=Booking.Status.COMPLETED
    )


def _busy_ranges(facility: Facility, start, end):
    return list(
        Booking.objects.filter(facility=facility, start_at__lt=end, end_at__gt=start)
        .filter(blocking_filter())
        .values_list("start_at", "end_at")
    )


def day_availability(facility: Facility, day: date) -> list[dict]:
    """Heures de la journée : libres, déjà réservées ou passées."""
    day_start, day_end = slot_bounds(day, facility.opening_hour, facility.closing_hour - facility.opening_hour)
    busy = _busy_ranges(facility, day_start, day_end)
    now = timezone.now()
    slots = []
    for hour in range(facility.opening_hour, facility.closing_hour):
        start, end = slot_bounds(day, hour, 1)
        if start <= now:
            status = "past"
        elif any(b_start < end and b_end > start for b_start, b_end in busy):
            status = "busy"
        else:
            status = "free"
        slots.append({"hour": hour, "label": f"{hour:02d}:00", "status": status})
    return slots


def calendar_days(facility: Facility, count: int = CALENDAR_DAYS) -> list[dict]:
    """Bande de jours du calendrier horizontal (jours déjà réservés en orange)."""
    today = timezone.localdate()
    window_start, _ = slot_bounds(today, 0, 1)
    window_end = window_start + timedelta(days=count)
    bookings = list(
        Booking.objects.filter(facility=facility, start_at__gte=window_start, start_at__lt=window_end)
        .filter(blocking_filter())
        .values_list("start_at", flat=True)
    )
    booked_days = {timezone.localtime(start).date() for start in bookings}
    days = []
    for offset in range(count):
        day = today + timedelta(days=offset)
        slots = day_availability(facility, day) if day in booked_days or offset == 0 else None
        full = slots is not None and not any(slot["status"] == "free" for slot in slots)
        days.append(
            {
                "date": day,
                "iso": day.isoformat(),
                "weekday": date_format(day, "D"),
                "day": day.day,
                "month": date_format(day, "M"),
                "booked": day in booked_days,
                "full": full,
            }
        )
    return days


def _validate_slot(facility: Facility, day: date, start_hour: int, hours: int):
    if not 1 <= hours <= MAX_HOURS:
        raise BookingError(f"La durée doit être comprise entre 1 et {MAX_HOURS} heures.")
    if start_hour < facility.opening_hour or start_hour + hours > facility.closing_hour:
        raise BookingError(f"L'espace est ouvert de {facility.hours_label}.")
    start_at, end_at = slot_bounds(day, start_hour, hours)
    now = timezone.now()
    if start_at <= now:
        raise BookingError("Ce créneau est déjà passé.")
    if start_at > now + timedelta(days=MAX_DAYS_AHEAD):
        raise BookingError(f"Les réservations sont ouvertes {MAX_DAYS_AHEAD} jours à l'avance au maximum.")
    return start_at, end_at


# --- Création et paiement --------------------------------------------------------------


def _slot_label(booking: Booking) -> str:
    start = timezone.localtime(booking.start_at)
    end = timezone.localtime(booking.end_at)
    return f"{start:%d/%m/%Y} de {start:%H} h à {end:%H} h"


@transaction.atomic
def create_booking(
    facility: Facility, client, day: date, start_hour: int, hours: int, note: str = "", team: tuple[int, int] | None = None
) -> Booking:
    """``team`` = (participants, heures de collecte) pour une cotisation d'équipe ; sinon le client paie tout."""
    from . import team as team_pay

    facility = Facility.objects.select_for_update().get(pk=facility.pk)
    if not facility.is_published:
        raise BookingError("Cet espace n'est pas ouvert aux réservations.")
    if client.pk == facility.manager_id:
        raise BookingError("Vous ne pouvez pas réserver votre propre espace.")
    start_at, end_at = _validate_slot(facility, day, start_hour, hours)
    release_expired_holds(facility)
    if _busy_ranges(facility, start_at, end_at):
        raise BookingError("Ce créneau vient d'être réservé. Choisissez une autre heure.")

    booking = Booking.objects.create(
        facility=facility,
        client=client,
        start_at=start_at,
        end_at=end_at,
        hours=hours,
        price=facility.hourly_price * hours,
        note=note[:300],
    )
    if team is not None:
        try:
            team_pay.check_captain(client)
            collection = team_pay.start(booking, client, *team)
        except team_pay.TeamError as error:
            raise BookingError(str(error)) from error
        notify(
            client,
            Notification.Kind.BOOKING_CREATED,
            f"Cotisation lancée : {facility.name}",
            f"{_slot_label(booking)}. Partage le lien à ton équipe : le créneau est gardé jusqu'au "
            f"{timezone.localtime(collection.deadline):%d/%m à %H h %M}.",
            url=collection.get_absolute_url(),
        )
        return booking
    try:
        payment = create_payment(
            payer=client,
            purpose=Payment.Purpose.BOOKING,
            amount=booking.price,
            description=f"Réservation {facility.name} · {_slot_label(booking)}",
            beneficiary=facility.manager,
            activity="facility_manager",
            target=booking,
            franchise_object_id=facility.pk,
            return_url=reverse("bookings:mine"),
        )
    except PaymentError as error:
        raise BookingError(str(error)) from error
    booking.payment = payment
    booking.save(update_fields=["payment"])
    notify(
        client,
        Notification.Kind.BOOKING_CREATED,
        f"Réservation créée : {facility.name}",
        f"{_slot_label(booking)}. Règle le paiement dans les 30 minutes pour garder ton créneau.",
        url=reverse("bookings:mine"),
    )
    return booking


def on_payment_success(payment: Payment) -> None:
    booking = Booking.objects.select_related("facility", "facility__manager").filter(payment=payment).first()
    if booking is None:
        return
    if booking.status != Booking.Status.PENDING:
        # Créneau libéré entre-temps (paiement trop tardif) : le client est remboursé.
        refund_payment(payment, "Créneau expiré avant le paiement : remboursement automatique.")
        return
    booking.paid_at = payment.paid_at
    booking.save(update_fields=["paid_at"])
    notify(
        booking.facility.manager,
        Notification.Kind.BOOKING_CREATED,
        f"Nouvelle réservation à confirmer : {booking.facility.name}",
        f"@{booking.client.username} · {_slot_label(booking)} · {booking.price:.0f} XAF payés.",
        url=reverse("bookings:received"),
    )


def on_payment_cancel(payment: Payment) -> None:
    Booking.objects.filter(payment=payment, status=Booking.Status.PENDING, paid_at__isnull=True).update(
        status=Booking.Status.CANCELLED, cancelled_by=Booking.CancelledBy.SYSTEM, cancelled_at=timezone.now()
    )


# --- Décisions et annulations ------------------------------------------------------------------


def _lock(booking: Booking) -> Booking:
    return Booking.objects.select_for_update().select_related("facility", "client", "payment").get(pk=booking.pk)


def _refund_if_paid(booking: Booking, reason: str, actor) -> bool:
    from . import team

    if team.refund_completed(booking, reason, actor):
        return True
    if booking.payment and booking.payment.status == Payment.Status.SUCCEEDED:
        refund_payment(booking.payment, reason, actor=actor)
        return True
    if booking.payment and booking.payment.is_pending:
        complete_payment(booking.payment, "cancel")
    return False


@transaction.atomic
def confirm_booking(booking: Booking, manager, message: str = "") -> Booking:
    booking = _lock(booking)
    if booking.facility.manager_id != manager.pk:
        raise BookingError("Cette réservation ne concerne pas vos espaces.")
    if booking.status != Booking.Status.PENDING:
        raise BookingError("Seule une réservation en attente peut être confirmée.")
    if not booking.is_paid:
        raise BookingError("Le client n'a pas encore payé cette réservation.")
    booking.status = Booking.Status.CONFIRMED
    booking.confirmed_at = timezone.now()
    booking.manager_message = message.strip()[:300]
    booking.save(update_fields=["status", "confirmed_at", "manager_message"])
    notify(
        booking.client,
        Notification.Kind.BOOKING_CONFIRMED,
        f"Réservation confirmée : {booking.facility.name}",
        f"{_slot_label(booking)}." + (f"\n\nMessage du gestionnaire : {booking.manager_message}" if booking.manager_message else ""),
        url=reverse("bookings:mine"),
    )
    return booking


@transaction.atomic
def refuse_booking(booking: Booking, manager, message: str) -> Booking:
    message = (message or "").strip()
    if not message:
        raise BookingError("Indiquez la raison du refus : elle sera envoyée au client.")
    booking = _lock(booking)
    if booking.facility.manager_id != manager.pk:
        raise BookingError("Cette réservation ne concerne pas vos espaces.")
    if booking.status != Booking.Status.PENDING:
        raise BookingError("Seule une réservation en attente peut être refusée.")
    booking.status = Booking.Status.REFUSED
    booking.manager_message = message[:300]
    booking.save(update_fields=["status", "manager_message"])
    refunded = _refund_if_paid(booking, f"Réservation refusée : {message}", manager)
    notify(
        booking.client,
        Notification.Kind.BOOKING_REFUSED,
        f"Réservation refusée : {booking.facility.name}",
        f"{_slot_label(booking)}.\nMotif : {message}" + ("\nTu as été remboursé." if refunded else ""),
        url=reverse("bookings:mine"),
    )
    return booking


def can_client_cancel(booking: Booking) -> bool:
    return booking.is_open and booking.hours_before_start >= FREE_CANCELLATION_HOURS


@transaction.atomic
def cancel_by_client(booking: Booking, client, reason: str = "") -> Booking:
    booking = _lock(booking)
    if booking.client_id != client.pk:
        raise BookingError("Cette réservation n'est pas la vôtre.")
    if not booking.is_open:
        raise BookingError("Cette réservation n'est plus active.")
    if booking.hours_before_start < FREE_CANCELLATION_HOURS:
        raise BookingError(
            "Moins de 24 h avant le créneau : seul le gestionnaire peut annuler. Contactez-le."
        )
    booking.status = Booking.Status.CANCELLED
    booking.cancelled_by = Booking.CancelledBy.CLIENT
    booking.cancelled_at = timezone.now()
    booking.save(update_fields=["status", "cancelled_by", "cancelled_at"])
    refunded = _refund_if_paid(booking, "Annulation gratuite par le client (plus de 24 h avant).", client)
    notify(
        booking.facility.manager,
        Notification.Kind.BOOKING_CANCELLED,
        f"Réservation annulée par le client : {booking.facility.name}",
        f"@{booking.client.username} · {_slot_label(booking)}" + (f"\nMotif : {reason.strip()}" if reason.strip() else "")
        + ("\nLe client a été remboursé." if refunded else ""),
        url=reverse("bookings:received"),
    )
    return booking


@transaction.atomic
def cancel_by_manager(booking: Booking, manager, reason: str) -> Booking:
    reason = (reason or "").strip()
    if not reason:
        raise BookingError("Indiquez la raison de l'annulation : elle sera envoyée au client.")
    booking = _lock(booking)
    if booking.facility.manager_id != manager.pk:
        raise BookingError("Cette réservation ne concerne pas vos espaces.")
    if not booking.is_open:
        raise BookingError("Cette réservation n'est plus active.")
    if booking.end_at <= timezone.now():
        raise BookingError("Ce créneau est déjà terminé.")
    booking.status = Booking.Status.CANCELLED
    booking.cancelled_by = Booking.CancelledBy.MANAGER
    booking.cancelled_at = timezone.now()
    booking.manager_message = reason[:300]
    booking.save(update_fields=["status", "cancelled_by", "cancelled_at", "manager_message"])
    refunded = _refund_if_paid(booking, f"Annulée par le gestionnaire : {reason}", manager)
    notify(
        booking.client,
        Notification.Kind.BOOKING_CANCELLED,
        f"Réservation annulée par le gestionnaire : {booking.facility.name}",
        f"{_slot_label(booking)}.\nMotif : {reason}" + ("\nTu as été remboursé intégralement." if refunded else ""),
        url=reverse("bookings:mine"),
    )
    return booking
