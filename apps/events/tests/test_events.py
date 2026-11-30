from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.events import services
from apps.events.models import EventRegistration, SportEvent
from apps.finance.models import LedgerEntry
from apps.notifications.models import Notification
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment
from apps.professional_profiles.models import OrganizerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def make_event(organizer, **extra):
    data = {
        "title": "10 km de la Réunification",
        "sport": "running",
        "city": "Yaoundé",
        "venue": "Stade Ahmadou Ahidjo",
        "starts_at": timezone.now() + timedelta(days=5),
        "description": "Course populaire, départ 7 h.",
        "capacity": 3,
        "price": 0,
        "status": SportEvent.Status.PUBLISHED,
    }
    data.update(extra)
    return SportEvent.objects.create(organizer=organizer, **data)


def pay(registration, outcome="success"):
    registration.refresh_from_db()
    choose_method(registration.payment, "mtn", "657318872")
    complete_payment(registration.payment, outcome)
    registration.refresh_from_db()
    return registration


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class EventTests(TestCase):
    def setUp(self):
        cache.clear()
        self.organizer = User.objects.create_user("orga", "orga@example.com", PASSWORD)
        OrganizerProfile.objects.create(user=self.organizer, organization_name="Yaoundé Runners")
        self.ana = User.objects.create_user("ana", "ana@example.com", PASSWORD)
        self.ben = User.objects.create_user("ben", "ben@example.com", PASSWORD)

    def test_free_registration_is_confirmed_at_once(self):
        event = make_event(self.organizer)
        registration = services.register(event, self.ana)
        self.assertEqual(registration.status, "confirmed")
        self.assertIsNone(registration.payment)
        self.assertTrue(Notification.objects.filter(recipient=self.ana, kind="event_confirmed").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.organizer, kind="event_registered").exists())
        with self.assertRaises(services.EventError):
            services.register(event, self.ana)

    def test_paid_registration_is_confirmed_by_payment_with_commission(self):
        event = make_event(self.organizer, price=5000)
        registration = services.register(event, self.ana)
        self.assertEqual((registration.status, registration.payment.amount, registration.payment.activity), ("pending", 5000, "organizer"))
        registration = pay(registration)
        self.assertEqual(registration.status, "confirmed")
        self.assertEqual(LedgerEntry.objects.get(payment=registration.payment).commission, 250)

    def test_capacity_and_organizer_rules(self):
        event = make_event(self.organizer, capacity=1)
        with self.assertRaises(services.EventError):
            services.register(event, self.organizer)
        services.register(event, self.ana)
        with self.assertRaises(services.EventError) as raised:
            services.register(event, self.ben)
        self.assertIn("Complet", str(raised.exception))

    def test_drafts_and_past_events_refuse_registrations(self):
        draft = make_event(self.organizer, status=SportEvent.Status.DRAFT)
        with self.assertRaises(services.EventError):
            services.register(draft, self.ana)
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 404)
        past = make_event(self.organizer, title="Passé", starts_at=timezone.now() - timedelta(hours=1))
        with self.assertRaises(services.EventError):
            services.register(past, self.ana)

    def test_member_cancels_until_24_hours_before_with_refund(self):
        event = make_event(self.organizer, price=5000)
        registration = pay(services.register(event, self.ana))
        services.cancel_by_member(registration, self.ana)
        registration.refresh_from_db()
        self.assertEqual((registration.status, registration.payment.status), ("refunded", Payment.Status.REFUNDED))
        soon = make_event(self.organizer, title="Demain", starts_at=timezone.now() + timedelta(hours=10))
        late = services.register(soon, self.ana)
        with self.assertRaises(services.EventError):
            services.cancel_by_member(late, self.ana)

    def test_unpaid_registration_frees_its_place_after_30_minutes(self):
        event = make_event(self.organizer, price=5000, capacity=1)
        registration = services.register(event, self.ana)
        EventRegistration.objects.filter(pk=registration.pk).update(created_at=timezone.now() - timedelta(minutes=31))
        self.assertEqual(services.places_left(event), 1)
        self.assertEqual(services.release_expired_holds(), 1)
        registration.refresh_from_db()
        self.assertEqual(registration.status, "cancelled")
        services.register(event, self.ben)

    def test_late_payment_after_expiry_is_refunded(self):
        event = make_event(self.organizer, price=5000)
        registration = services.register(event, self.ana)
        choose_method(registration.payment, "card")
        EventRegistration.objects.filter(pk=registration.pk).update(status="cancelled")
        complete_payment(registration.payment, "success")
        registration.payment.refresh_from_db()
        self.assertEqual(registration.payment.status, Payment.Status.REFUNDED)

    def test_cancelling_the_event_refunds_and_notifies_everyone(self):
        event = make_event(self.organizer, price=5000)
        paid = pay(services.register(event, self.ana))
        pending = services.register(event, self.ben)
        with self.assertRaises(services.EventError):
            services.cancel_event(event, self.organizer, "")
        self.assertEqual(services.cancel_event(event, self.organizer, "Alerte météo"), 2)
        paid.refresh_from_db()
        pending.refresh_from_db()
        self.assertEqual((paid.status, pending.status), ("refunded", "cancelled"))
        self.assertEqual(Notification.objects.filter(kind="event_cancelled", recipient__in=[self.ana, self.ben]).count(), 2)

    def test_organizer_removes_a_registration(self):
        event = make_event(self.organizer, price=5000)
        registration = pay(services.register(event, self.ana))
        self.client.force_login(self.organizer)
        self.client.post(reverse("events:remove_registration", args=[registration.pk]))
        registration.refresh_from_db()
        self.assertEqual(registration.status, "refunded")

    def test_past_published_events_become_finished(self):
        event = make_event(self.organizer, starts_at=timezone.now() - timedelta(hours=8))
        self.assertEqual(services.finish_past_events(), 1)
        event.refresh_from_db()
        self.assertEqual(event.status, "finished")

    def test_create_publish_and_form_rules(self):
        self.client.force_login(self.organizer)
        start = (timezone.localtime() + timedelta(days=10)).strftime("%Y-%m-%dT%H:%M")
        data = {"title": "Tournoi de five", "sport": "football", "city": "Douala", "venue": "Five Arena",
                "starts_at": start, "capacity": 40, "price": 50, "description": "Équipes de 5."}
        response = self.client.post(reverse("events:create"), data)
        self.assertContains(response, "Gratuit (0) ou 100 XAF minimum.")
        self.client.post(reverse("events:create"), {**data, "price": 2000})
        event = SportEvent.objects.get()
        self.assertEqual(event.status, "draft")
        self.client.post(reverse("events:publish", args=[event.pk]))
        event.refresh_from_db()
        self.assertEqual(event.status, "published")
        self.client.force_login(self.ana)
        self.assertRedirects(self.client.get(reverse("events:create")), reverse("pro:apply") + "?activite=organizer", fetch_redirect_response=False)

    def test_pages(self):
        event = make_event(self.organizer)
        make_event(self.organizer, title="Brouillon secret", status=SportEvent.Status.DRAFT)
        response = self.client.get(reverse("events:list"))
        self.assertContains(response, "10 km de la Réunification")
        self.assertNotContains(response, "Brouillon secret")
        self.assertContains(self.client.get(event.get_absolute_url()), "S'inscrire gratuitement")
        self.client.force_login(self.ana)
        self.client.post(reverse("events:register", args=[event.slug]))
        self.assertContains(self.client.get(reverse("events:mine")), "10 km de la Réunification")
        self.client.force_login(self.organizer)
        self.assertContains(self.client.get(reverse("events:registrations", args=[event.pk])), "@ana")
