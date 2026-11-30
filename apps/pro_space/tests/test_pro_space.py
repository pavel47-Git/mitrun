from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.events.models import EventRegistration, SportEvent
from apps.facilities.models import Facility
from apps.finance.models import LedgerEntry, ProClick
from apps.offers import services as offers
from apps.offers.models import Offer
from apps.payments.services import choose_method, complete_payment
from apps.posts.models import Post
from apps.pro_space import health, stats
from apps.professional_profiles.models import CoachProfile, FacilityManagerProfile
from apps.profiles.models import Follow

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def subscribe(offer, member):
    purchase = offers.start_subscription(offer, member)
    choose_method(purchase.payment, "mtn", "657318872")
    complete_payment(purchase.payment, "success")
    purchase.refresh_from_db()
    return purchase


class HealthScoreTests(SimpleTestCase):
    def test_metric_scores(self):
        self.assertEqual(health.metric_score(0, 0), health.IDLE_SCORE)
        self.assertEqual(health.metric_score(5, 0), 100)
        self.assertEqual(health.metric_score(10, 10), 60)
        self.assertEqual(health.metric_score(20, 10), 100)
        self.assertEqual(health.metric_score(15, 10), 80)
        self.assertEqual(health.metric_score(5, 10), 30)
        self.assertEqual(health.metric_score(0, 10), 0)

    def test_grades(self):
        self.assertEqual(health.grade_of(85)[0], "Excellente")
        self.assertEqual(health.grade_of(65)[0], "Bonne")
        self.assertEqual(health.grade_of(45)[0], "À relancer")
        self.assertEqual(health.grade_of(10)[0], "Faible")

    def test_delta_percent(self):
        self.assertIsNone(stats.delta_percent(5, 0))
        self.assertEqual(stats.delta_percent(15, 10), 50)
        self.assertEqual(stats.delta_percent(5, 10), -50)


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class ProSpaceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.coach = User.objects.create_user("coachpaul", "paul@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="fitness")
        self.member = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)
        self.offer = Offer.objects.create(
            owner=self.coach, activity="coach", kind="session_pack", title="10 séances", description="x",
            price=20000, sessions=10, validity_days=60,
        )

    def test_access_is_reserved_to_validated_pros(self):
        self.client.force_login(self.member)
        self.assertRedirects(self.client.get(reverse("pro_space:home")), reverse("pro:apply"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("pro_space:live")).status_code, 302)

    def test_home_shows_health_kpis_and_shortcuts(self):
        subscribe(self.offer, self.member)
        Follow.objects.create(follower=self.member, following=self.coach)
        Post.objects.create(author=self.coach, text="Séance du jour")
        self.client.force_login(self.coach)
        response = self.client.get(reverse("pro_space:home"))
        self.assertContains(response, "Santé de l'activité")
        self.assertContains(response, reverse("offers:mine"))
        self.assertNotContains(response, reverse("marketplace:orders_received"))
        keys = [kpi["key"] for kpi in response.context["kpis"]]
        self.assertEqual(keys[:5], ["net", "followers", "visits", "posts", "subscriptions"])
        self.assertEqual(response.context["kpis"][0]["value"], 20000)
        self.assertGreaterEqual(response.context["health"].score, 60)

    def test_live_payload_series_calendar_and_transactions(self):
        purchase = subscribe(self.offer, self.member)
        self.client.force_login(self.coach)
        data = self.client.get(reverse("pro_space:live")).json()
        self.assertEqual(len(data["series"]["days"]), 30)
        self.assertEqual(data["series"]["net"][-1], 20000)
        self.assertEqual(data["series"]["activity"][-1], 1)
        self.assertEqual(len(data["calendar"]), 7 * (stats.CALENDAR_WEEKS - 1) + timezone.localdate().weekday() + 1)
        self.assertEqual(data["transactions"][0]["receipt"], purchase.payment.receipt.number)
        self.assertIn("updated_at", data)

    def test_previous_window_gives_a_delta(self):
        older = subscribe(self.offer, self.member)
        LedgerEntry.objects.filter(payment=older.payment).update(created_at=timezone.now() - timedelta(days=40))
        subscribe(self.offer, self.member)
        subscribe(self.offer, self.member)
        net = next(k for k in stats.kpis(self.coach) if k["key"] == "net")
        self.assertEqual((net["value"], net["previous"], net["delta"]), (40000, 20000, 100))

    def test_health_drops_and_gives_advice_when_activity_falls(self):
        for _ in range(3):
            Post.objects.filter(pk=Post.objects.create(author=self.coach, text="x").pk).update(created_at=timezone.now() - timedelta(days=45))
        result = health.compute(self.coach)
        self.assertLess(result.score, 50)
        self.assertTrue(any("Publie" in tip for tip in result.advice))
        self.assertTrue(any("Vérifié" in tip for tip in result.advice))

    def test_revenue_page_and_franchise_progress(self):
        subscribe(self.offer, self.member)
        for index in range(3):
            ProClick.objects.create(kind=ProClick.Kind.COACH, target_id=self.coach.pk, owner=self.coach, visitor_key=f"v{index}")
        self.client.force_login(self.coach)
        response = self.client.get(reverse("pro_space:revenue"))
        self.assertEqual(response.context["summary"]["all_time"]["gross"], 20000)
        bar = response.context["franchise"][0]
        self.assertEqual((bar["done"], bar["total"], bar["complete"]), (3, 7, False))
        self.assertContains(response, "3 / 7")

    def test_csv_exports(self):
        evil = Offer.objects.create(
            owner=self.coach, activity="coach", kind="monthly", title="=HYPERLINK(\"http://x\")", description="x",
            price=15000, validity_days=30,
        )
        subscribe(evil, self.member)
        self.client.force_login(self.coach)
        response = self.client.get(reverse("pro_space:export_transactions"))
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment", response["Content-Disposition"])
        content = response.content.decode("utf-8")
        self.assertTrue(content.startswith("﻿Date;Reçu;Objet"))
        self.assertIn("15000", content)
        self.assertNotIn(';=HYPERLINK', content.replace('"', ""))
        stats_csv = self.client.get(reverse("pro_space:export_stats"), {"jours": 30}).content.decode("utf-8")
        self.assertEqual(len(stats_csv.strip().splitlines()), 31)


class PersonalSpaceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.member = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)
        self.manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=self.manager, structure_name="Arena")
        self.facility = Facility.objects.create(manager=self.manager, name="Five Arena", kind="football", description="x",
                                                address="x", city="Douala", capacity=10, hourly_price=15000, status="published")

    def test_counters_and_agenda(self):
        start = timezone.now() + timedelta(days=2)
        Booking.objects.create(facility=self.facility, client=self.member, start_at=start, end_at=start + timedelta(hours=1),
                               hours=1, price=15000, status=Booking.Status.CONFIRMED)
        event = SportEvent.objects.create(organizer=self.manager, title="10 km de Douala", sport="running", city="Douala", venue="Stade",
                                          description="x", capacity=10, starts_at=timezone.now() + timedelta(days=1), status="published")
        EventRegistration.objects.create(event=event, member=self.member, status="confirmed")
        self.client.force_login(self.member)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.context["counts"], {"bookings": 1, "subscriptions": 0, "events": 1})
        titles = [item["title"] for item in response.context["agenda"]]
        self.assertEqual(titles, ["10 km de Douala", "Five Arena"])
        self.assertContains(response, "Mes prochains rendez-vous")
        self.assertContains(response, reverse("posts:create"))
        self.assertNotContains(response, "Ouvrir mon espace pro")

    def test_pro_members_get_the_pro_space_link(self):
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("accounts:dashboard")), reverse("pro_space:home"))
