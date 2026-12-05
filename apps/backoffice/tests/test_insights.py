from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.backoffice import insights
from apps.bookings.models import Booking
from apps.facilities.models import Facility
from apps.finance.models import LedgerEntry
from apps.marketplace.models import Category, Order, OrderItem, Product, Shop
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment, create_payment
from apps.professional_profiles.models import CoachProfile, ProfessionalApplication
from apps.reports.services import file_report
from apps.posts.models import Post

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def paid(payer, amount, method="mtn", phone="657318872"):
    payment = create_payment(payer=payer, purpose=Payment.Purpose.ORDER, amount=amount, description="Achat de test")
    choose_method(payment, method, phone)
    return complete_payment(payment, "success")


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class InsightsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.athlete = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)
        self.coach = User.objects.create_user("coach", "coach@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="football")

    def test_finances_split_mobile_money_and_card(self):
        paid(self.athlete, 10000, "mtn")
        paid(self.athlete, 6000, "orange", "699123456")
        paid(self.athlete, 4000, "card", "")
        data = insights.finances()
        self.assertEqual(data["revenue"], 20000)
        self.assertEqual(data["mobile_money"], 16000)
        self.assertEqual(data["mobile_money_share"], 80)
        shares = {m["key"]: m["share"] for m in data["methods"]}
        self.assertEqual(shares, {"mtn": 50, "orange": 30, "card": 20})
        self.assertEqual(sum(data["series_revenue"]["values"]), 20000)
        self.assertEqual(len(data["series_revenue"]["days"]), insights.WINDOW)
        self.assertEqual(data["commissions"], int(sum(e.commission for e in LedgerEntry.objects.all())))

    def test_members_count_athletes_apart_from_pros_and_team(self):
        data = insights.members()
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["athletes"], 1)
        self.assertEqual(data["pros"], 1)
        self.assertEqual(data["new_rate"], 100)

    def test_coaches_and_pending_applications(self):
        ProfessionalApplication.objects.create(
            user=self.athlete, activity="coach", discipline="tennis", description="x",
            accepted_pro_terms_at=timezone.now(), pro_terms_version="2026-11",
        )
        data = insights.coaches()
        self.assertEqual(data["validated"], 1)
        self.assertEqual(data["pending"], 1)

    def test_facility_occupancy(self):
        manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        facility = Facility.objects.create(
            manager=manager, name="Five", kind="five", city="Douala", address="x", description="x", capacity=10,
            hourly_price=10000, opening_hour=8, closing_hour=18, status=Facility.Status.PUBLISHED,
        )
        start = timezone.now() + timedelta(days=2)
        Booking.objects.create(facility=facility, client=self.athlete, start_at=start, end_at=start + timedelta(hours=3),
                               hours=3, price=30000, status=Booking.Status.CONFIRMED)
        data = insights.facilities()
        self.assertEqual(data["online"], 1)
        self.assertEqual(data["hours_next"], 3)
        self.assertEqual(data["capacity_next"], 10 * insights.WINDOW)
        self.assertEqual(data["occupancy"], 1.0)

    def test_shop_sales_basket_and_best_sellers(self):
        seller = User.objects.create_user("vendeur", "vendeur@example.com", PASSWORD)
        shop = Shop.objects.create(owner=seller, name="Kmer Sport", city="Douala")
        category = Category.objects.first()
        ball = Product.objects.create(shop=shop, name="Ballon", category=category, condition="new", price=5000, stock=3, description="x")
        for total, quantity, status in ((10000, 2, Order.Status.PAID), (5000, 1, Order.Status.DELIVERED), (5000, 1, Order.Status.CANCELLED)):
            order = Order.objects.create(buyer=self.athlete, shop=shop, total=total, status=status, address="x", city="Douala", phone="657318872")
            OrderItem.objects.create(order=order, product=ball, name="Ballon", unit_price=5000, quantity=quantity)
        data = insights.shop()
        self.assertEqual(data["sales"], 15000)
        self.assertEqual(data["orders"], 2)
        self.assertEqual(data["basket"], 7500)
        self.assertEqual(data["top"][0]["name"], "Ballon")
        self.assertEqual(data["top"][0]["sold"], 3)
        self.assertEqual(data["top"][0]["revenue"], 15000)

    def test_quality_lists_every_banner_slot(self):
        post = Post.objects.create(author=self.coach, text="Spam")
        file_report(reporter=self.athlete, target=post, reason="spam")
        data = insights.quality()
        self.assertEqual(data["reports_open"], 1)
        self.assertEqual(len(data["pages"]), 6)
        self.assertTrue(all(page["edit"] for page in data["pages"]))

    def test_live_endpoint_is_staff_only(self):
        url = reverse("backoffice:live")
        self.client.force_login(self.athlete)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.staff)
        paid(self.athlete, 2500)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["values"]["revenue"], 2500)
        self.assertIn("no-cache", response.headers.get("Cache-Control", ""))

    def test_control_center_renders_all_areas(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("backoffice:dashboard"))
        for title in ("Tableau de bord général", "Finances", "Volume Mobile Money", "Utilisateurs", "Communauté",
                      "Événements", "Coachs", "Espaces sportifs", "Boutique", "Types de comptes", "Qualité",
                      "Gestion des médias", "À traiter"):
            self.assertContains(response, title)
