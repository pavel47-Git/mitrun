from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.bookings import services
from apps.bookings.models import Booking
from apps.facilities.models import Facility
from apps.finance.models import LedgerEntry
from apps.notifications.models import Notification
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment
from apps.professional_profiles.models import FacilityManagerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def make_facility(manager, **extra):
    data = {
        "name": "Five Arena",
        "kind": Facility.Kind.FIVE,
        "description": "Terrain synthétique éclairé.",
        "address": "Rue 1.234",
        "city": "Douala",
        "capacity": 10,
        "hourly_price": 15000,
        "opening_hour": 8,
        "closing_hour": 22,
        "status": Facility.Status.PUBLISHED,
    }
    data.update(extra)
    return Facility.objects.create(manager=manager, **data)


def pay(booking):
    choose_method(booking.payment, "mtn", "657318872")
    complete_payment(booking.payment, "success")
    booking.refresh_from_db()
    return booking


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class BookingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=self.manager, structure_name="Arena SARL")
        self.client_user = User.objects.create_user("joueur", "joueur@example.com", PASSWORD)
        self.facility = make_facility(self.manager)
        self.day = timezone.localdate() + timedelta(days=3)

    def book(self, start=10, hours=2, user=None):
        return services.create_booking(self.facility, user or self.client_user, self.day, start, hours)

    def test_booking_creates_a_payment_with_the_right_price(self):
        booking = self.book(hours=2)
        self.assertEqual(booking.price, 30000)
        self.assertEqual(booking.status, Booking.Status.PENDING)
        payment = booking.payment
        self.assertEqual((payment.amount, payment.beneficiary, payment.purpose), (30000, self.manager, "booking"))
        self.assertEqual(payment.franchise_object_id, self.facility.pk)
        self.assertEqual(timezone.localtime(booking.start_at).hour, 10)
        self.assertEqual((booking.end_at - booking.start_at).seconds, 7200)

    def test_overlapping_slots_are_refused(self):
        self.book(start=10, hours=2)
        other = User.objects.create_user("autre", "autre@example.com", PASSWORD)
        for start, hours in ((11, 1), (9, 2), (10, 4)):
            with self.subTest(start=start), self.assertRaises(services.BookingError):
                self.book(start=start, hours=hours, user=other)
        # Le créneau qui suit immédiatement reste libre.
        self.book(start=12, hours=1, user=other)

    def test_slot_rules(self):
        with self.assertRaises(services.BookingError):
            self.book(start=6)  # avant l'ouverture
        with self.assertRaises(services.BookingError):
            self.book(start=21, hours=2)  # après la fermeture
        with self.assertRaises(services.BookingError):
            self.book(hours=7)
        with self.assertRaises(services.BookingError):
            services.create_booking(self.facility, self.client_user, timezone.localdate() - timedelta(days=1), 10, 1)
        with self.assertRaises(services.BookingError):
            services.create_booking(self.facility, self.manager, self.day, 10, 1)

    def test_drafts_cannot_be_booked(self):
        self.facility.status = Facility.Status.DRAFT
        self.facility.save()
        with self.assertRaises(services.BookingError):
            self.book()

    def test_unpaid_hold_expires_after_thirty_minutes(self):
        booking = self.book()
        Booking.objects.filter(pk=booking.pk).update(created_at=timezone.now() - timedelta(minutes=31))
        other = User.objects.create_user("autre", "autre@example.com", PASSWORD)
        self.book(user=other)
        booking.refresh_from_db()
        self.assertEqual((booking.status, booking.cancelled_by), (Booking.Status.CANCELLED, "system"))
        self.assertEqual(booking.payment.status, Payment.Status.CANCELLED)

    def test_payment_notifies_the_manager_and_applies_franchise(self):
        booking = pay(self.book())
        self.assertTrue(booking.is_paid)
        self.assertTrue(Notification.objects.filter(recipient=self.manager, kind="booking_created").exists())
        entry = LedgerEntry.objects.get(payment=booking.payment)
        self.assertTrue(entry.franchise_applied)  # moins de 7 visites uniques sur cet espace

    def test_manager_confirms_after_payment(self):
        booking = self.book()
        with self.assertRaises(services.BookingError):
            services.confirm_booking(booking, self.manager)
        pay(booking)
        services.confirm_booking(booking, self.manager, "À samedi !")
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        notification = Notification.objects.get(recipient=self.client_user, kind="booking_confirmed")
        self.assertIn("À samedi", notification.message)

    def test_refusal_requires_a_message_and_refunds(self):
        booking = pay(self.book())
        with self.assertRaises(services.BookingError):
            services.refuse_booking(booking, self.manager, "")
        services.refuse_booking(booking, self.manager, "Terrain en travaux ce jour-là.")
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.REFUSED)
        self.assertEqual(booking.payment.status, Payment.Status.REFUNDED)

    def test_client_can_cancel_for_free_more_than_24h_before(self):
        booking = pay(self.book())
        services.cancel_by_client(booking, self.client_user)
        booking.refresh_from_db()
        self.assertEqual((booking.status, booking.cancelled_by), (Booking.Status.CANCELLED, "client"))
        self.assertEqual(booking.payment.status, Payment.Status.REFUNDED)
        self.assertTrue(Notification.objects.filter(recipient=self.manager, kind="booking_cancelled").exists())

    def test_client_cannot_cancel_less_than_24h_before(self):
        booking = pay(self.book())
        soon = timezone.now() + timedelta(hours=5)
        Booking.objects.filter(pk=booking.pk).update(start_at=soon, end_at=soon + timedelta(hours=2))
        with self.assertRaises(services.BookingError):
            services.cancel_by_client(booking, self.client_user)
        # Le gestionnaire peut annuler, et le client est remboursé.
        services.cancel_by_manager(booking, self.manager, "Coupure d'électricité.")
        booking.refresh_from_db()
        self.assertEqual((booking.status, booking.cancelled_by), (Booking.Status.CANCELLED, "manager"))
        self.assertEqual(booking.payment.status, Payment.Status.REFUNDED)

    def test_cancelled_slot_becomes_free_again(self):
        booking = pay(self.book())
        services.cancel_by_client(booking, self.client_user)
        other = User.objects.create_user("autre", "autre@example.com", PASSWORD)
        self.book(user=other)

    def test_past_confirmed_bookings_become_completed(self):
        booking = pay(self.book())
        services.confirm_booking(booking, self.manager)
        past = timezone.now() - timedelta(days=2)
        Booking.objects.filter(pk=booking.pk).update(start_at=past, end_at=past + timedelta(hours=2))
        services.complete_past_bookings()
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.COMPLETED)

    def test_calendar_marks_booked_days_in_orange(self):
        self.book()
        days = {day["iso"]: day for day in services.calendar_days(self.facility)}
        self.assertTrue(days[self.day.isoformat()]["booked"])
        slots = {slot["hour"]: slot["status"] for slot in services.day_availability(self.facility, self.day)}
        self.assertEqual((slots[10], slots[11], slots[12]), ("busy", "busy", "free"))

    def test_booking_views(self):
        self.client.force_login(self.client_user)
        response = self.client.post(
            reverse("bookings:book", args=[self.facility.pk]),
            {"date": self.day.isoformat(), "start_hour": 14, "hours": 1},
        )
        booking = Booking.objects.get()
        self.assertRedirects(response, reverse("payments:checkout", args=[booking.payment.reference]), fetch_redirect_response=False)
        self.assertContains(self.client.get(reverse("bookings:mine")), "À payer")
        # Le gestionnaire ne voit pas les réservations non payées.
        self.client.force_login(self.manager)
        self.assertNotContains(self.client.get(reverse("bookings:received")), "@joueur")
        pay(booking)
        self.assertContains(self.client.get(reverse("bookings:received")), "@joueur")
        self.client.post(reverse("bookings:manager_action", args=[booking.pk]), {"action": "confirm"})
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)

    def test_other_members_cannot_act_on_bookings(self):
        booking = pay(self.book())
        intruder = User.objects.create_user("intrus", "intrus@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=intruder, structure_name="Autre")
        self.client.force_login(intruder)
        self.assertEqual(self.client.post(reverse("bookings:manager_action", args=[booking.pk]), {"action": "confirm"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("bookings:cancel", args=[booking.pk])).status_code, 404)

    def test_visitor_must_log_in_to_book(self):
        response = self.client.post(reverse("bookings:book", args=[self.facility.pk]), {"date": self.day.isoformat(), "start_hour": 10, "hours": 1})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertFalse(Booking.objects.exists())
