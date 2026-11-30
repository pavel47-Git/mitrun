from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.facilities.models import Facility
from apps.offers import services as offers
from apps.offers.models import Offer
from apps.payments.services import choose_method, complete_payment
from apps.pro_space import panels
from apps.professional_profiles.models import CoachProfile, FacilityManagerProfile, SellerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class RolePanelTests(TestCase):
    def setUp(self):
        cache.clear()
        self.member = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)

    def test_coach_panel_follows_active_athletes(self):
        coach = User.objects.create_user("coach", "coach@example.com", PASSWORD, role="coach")
        CoachProfile.objects.create(user=coach, discipline="running")
        offer = Offer.objects.create(owner=coach, activity="coach", kind="session_pack", title="Pack 8", description="x",
                                     price=16000, sessions=8, validity_days=60)
        purchase = offers.start_subscription(offer, self.member)
        choose_method(purchase.payment, "mtn", "657318872")
        complete_payment(purchase.payment, "success")
        panel = panels.role_panel(coach)
        self.assertEqual(panel["kind"], "coach")
        stats = {label: value for label, value, _ in panel["stats"]}
        self.assertEqual(stats["Athlètes actifs"], 1)
        self.assertEqual(stats["Séances à donner"], 8)
        self.assertEqual(panel["rows"][0]["title"], self.member.display_name)

    def test_facility_panel_shows_the_week_planning(self):
        manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD, role="facility_manager")
        FacilityManagerProfile.objects.create(user=manager, structure_name="Five Arena")
        facility = Facility.objects.create(manager=manager, name="Five Arena", kind="five", city="Douala", address="x",
                                           description="x", capacity=10, hourly_price=10000, opening_hour=8,
                                           closing_hour=22, status=Facility.Status.PUBLISHED)
        start = timezone.now() + timedelta(days=1)
        Booking.objects.create(facility=facility, client=self.member, start_at=start, end_at=start + timedelta(hours=2),
                               hours=2, price=20000, status=Booking.Status.CONFIRMED)
        Booking.objects.create(facility=facility, client=self.member, start_at=start + timedelta(days=12),
                               end_at=start + timedelta(days=12, hours=1), hours=1, price=10000, status=Booking.Status.CONFIRMED)
        panel = panels.role_panel(manager)
        self.assertEqual(panel["kind"], "facility_manager")
        self.assertEqual(len(panel["rows"]), 1)  # seule la réservation des 7 prochains jours
        self.assertIn("@sportif", panel["rows"][0]["meta"])

    def test_panel_follows_the_active_mode(self):
        pro = User.objects.create_user("double", "double@example.com", PASSWORD, role="seller")
        CoachProfile.objects.create(user=pro, discipline="fitness")
        SellerProfile.objects.create(user=pro, business_name="Shop")
        self.assertEqual(panels.role_panel(pro)["kind"], "seller")
        pro.role = "coach"
        pro.save(update_fields=["role"])
        self.assertEqual(panels.role_panel(pro)["kind"], "coach")
        pro.role = "athlete"
        pro.save(update_fields=["role"])
        self.assertIsNotNone(panels.role_panel(pro))

    def test_pro_home_renders_the_bento_and_panel(self):
        coach = User.objects.create_user("coach", "coach@example.com", PASSWORD, role="coach")
        CoachProfile.objects.create(user=coach, discipline="running")
        self.client.force_login(coach)
        response = self.client.get(reverse("pro_space:home"))
        self.assertContains(response, "dash-grid")
        self.assertContains(response, "Mes athlètes suivis")
        self.assertContains(response, "Santé de l'activité")
        self.assertContains(response, 'data-chart="net"')
        self.assertContains(response, "Live")

    def test_member_without_pro_activity_has_no_panel(self):
        self.assertIsNone(panels.role_panel(self.member))
