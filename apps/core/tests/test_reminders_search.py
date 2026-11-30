from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.core.models import ReminderLog
from apps.core.reminders import maybe_send_for, send_due_reminders
from apps.events.models import EventRegistration, SportEvent
from apps.facilities.models import Facility
from apps.finance.models import BoostSubscription
from apps.notifications.models import Notification
from apps.offers.models import Offer, OfferPurchase
from apps.payments.services import create_payment
from apps.posts.models import Post
from apps.professional_profiles.models import CoachProfile, FacilityManagerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"


class ReminderTests(TestCase):
    def setUp(self):
        cache.clear()
        self.ana = User.objects.create_user("ana", "ana@example.com", PASSWORD)
        self.manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=self.manager, structure_name="Arena")
        self.facility = Facility.objects.create(
            manager=self.manager, name="Five Arena", kind="football", description="x", address="Bonamoussadi",
            city="Douala", capacity=10, hourly_price=15000, status="published",
        )

    def reminders(self, user):
        return Notification.objects.filter(recipient=user, kind="reminder")

    def test_booking_eve_is_sent_once(self):
        start = timezone.now() + timedelta(hours=20)
        Booking.objects.create(facility=self.facility, client=self.ana, start_at=start, end_at=start + timedelta(hours=1),
                               hours=1, price=15000, status=Booking.Status.CONFIRMED)
        far = timezone.now() + timedelta(days=3)
        Booking.objects.create(facility=self.facility, client=self.ana, start_at=far, end_at=far + timedelta(hours=1),
                               hours=1, price=15000, status=Booking.Status.CONFIRMED)
        send_due_reminders()
        send_due_reminders()
        self.assertEqual(self.reminders(self.ana).count(), 1)
        self.assertIn("Five Arena", self.reminders(self.ana).get().title)

    def test_event_eve(self):
        event = SportEvent.objects.create(
            organizer=self.manager, title="10 km", sport="running", city="Douala", venue="Stade", description="x",
            capacity=10, starts_at=timezone.now() + timedelta(hours=12), status=SportEvent.Status.PUBLISHED,
        )
        EventRegistration.objects.create(event=event, member=self.ana, status=EventRegistration.Status.CONFIRMED)
        self.assertEqual(send_due_reminders()["événements"], 1)
        self.assertEqual(ReminderLog.objects.get().kind, "event")

    def test_subscription_ending_unless_renewed(self):
        offer = Offer.objects.create(owner=self.manager, activity="facility_manager", kind="monthly", facility=self.facility,
                                     title="Accès 30 jours", description="x", price=15000, validity_days=30)
        now = timezone.now()
        purchase = OfferPurchase.objects.create(offer=offer, member=self.ana, title=offer.title, price=15000, status="active",
                                                starts_at=now - timedelta(days=28), ends_at=now + timedelta(days=2))
        renewal = OfferPurchase.objects.create(offer=offer, member=self.ana, title=offer.title, price=15000, status="active",
                                               starts_at=purchase.ends_at, ends_at=purchase.ends_at + timedelta(days=30))
        self.assertEqual(send_due_reminders()["abonnements"], 0)
        renewal.delete()
        self.assertEqual(send_due_reminders()["abonnements"], 1)

    def test_booster_ending_soon(self):
        payment = create_payment(payer=self.manager, purpose="booster", amount=2500, description="Booster")
        now = timezone.now()
        BoostSubscription.objects.create(user=self.manager, payment=payment, starts_at=now - timedelta(days=28), ends_at=now + timedelta(days=2))
        send_due_reminders()
        self.assertTrue(self.reminders(self.manager).filter(title__contains="Booster").exists())

    def test_navigation_trigger_runs_at_most_every_10_minutes(self):
        self.assertTrue(maybe_send_for(self.ana))
        self.assertFalse(maybe_send_for(self.ana))
        start = timezone.now() + timedelta(hours=5)
        Booking.objects.create(facility=self.facility, client=self.ana, start_at=start, end_at=start + timedelta(hours=1),
                               hours=1, price=15000, status=Booking.Status.CONFIRMED)
        cache.clear()
        self.client.force_login(self.ana)
        self.client.get(reverse("core:home"))
        self.assertEqual(self.reminders(self.ana).count(), 1)

    def test_management_command(self):
        out = StringIO()
        call_command("mitrun_rappels", stdout=out)
        self.assertIn("rappel(s) envoyé(s)", out.getvalue())
        self.assertIn("Entretien", out.getvalue())


class SearchTests(TestCase):
    def setUp(self):
        cache.clear()
        self.coach = User.objects.create_user("paulcoach", "paul@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="football", city="Douala")
        self.manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=self.manager, structure_name="Arena")
        Facility.objects.create(manager=self.manager, name="Five Arena", kind="football", description="Terrain synthétique",
                                address="Bonamoussadi", city="Douala", capacity=10, hourly_price=15000, status="published")
        Facility.objects.create(manager=self.manager, name="Piscine du Lac", kind="pool", description="Bassin 25 m",
                                address="Lac", city="Yaoundé", capacity=30, hourly_price=3000, status="published")
        Post.objects.create(author=self.coach, text="Séance de football ce soir à Douala")

    def search(self, query, **extra):
        return self.client.get(reverse("core:search"), {"q": query}, **extra)

    def test_several_words_must_all_match(self):
        response = self.search("foot douala")
        found = {s.key: [str(i) for i in s.items] for s in response.context["sections"] if s.total}
        self.assertIn("Five Arena", found["espaces"])
        self.assertNotIn("Piscine du Lac", found.get("espaces", []))
        self.assertTrue(found["coachs"])
        self.assertTrue(found["publications"])
        self.assertContains(response, "Five Arena")

    def test_open_to_visitors_and_empty_states(self):
        self.assertContains(self.search(""), "Que cherches-tu ?")
        self.assertContains(self.search("x"), "au moins 2 caractères")
        self.assertContains(self.search("curling"), "Aucun résultat")

    def test_live_fragment(self):
        response = self.client.get(reverse("core:search"), {"q": "piscine", "fragment": 1}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertContains(response, "Piscine du Lac")
        self.assertNotContains(response, "<html")

    @override_settings(MITRUN_RATE_LIMITS={"search": (2, 60)})
    def test_search_is_rate_limited(self):
        self.search("foot")
        self.search("foot")
        self.assertEqual(self.search("foot").status_code, 429)
