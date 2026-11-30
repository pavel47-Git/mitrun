from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.accounts import athlete
from apps.communities.models import Community, CommunityMembership
from apps.marketplace.models import Order, Shop

User = get_user_model()
PASSWORD = "Sport!Douala2026"


class AthleteDashboardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.member = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)
        seller = User.objects.create_user("vendeur", "vendeur@example.com", PASSWORD)
        self.shop = Shop.objects.create(owner=seller, name="Kmer Sport", city="Douala")

    def order(self, status):
        return Order.objects.create(buyer=self.member, shop=self.shop, total=12000, status=status,
                                    address="x", city="Douala", phone="657318872")

    def test_order_tracking_steps(self):
        self.order(Order.Status.SHIPPED)
        self.order(Order.Status.CANCELLED)
        rows = athlete.orders(self.member)
        steps = {row["status_key"]: (row["step"], row["closed"]) for row in rows}
        self.assertEqual(steps["shipped"], (3, False))
        self.assertEqual(steps["cancelled"], (0, True))

    def test_communities_with_member_count(self):
        community = Community.objects.create(name="Runners", slug="runners", sport="running", visibility="public",
                                             creator=self.member, description="x", photo="communities/x.jpg")
        CommunityMembership.objects.create(community=community, user=self.member, role="owner")
        rows = athlete.communities(self.member)
        self.assertEqual(rows[0]["name"], "Runners")
        self.assertEqual(rows[0]["members"], 1)

    def test_dashboard_shows_orders_and_communities(self):
        self.order(Order.Status.PAID)
        self.client.force_login(self.member)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(response, "Suivi de mes commandes")
        self.assertContains(response, "Kmer Sport")
        self.assertContains(response, "Mes communautés")
        self.assertContains(response, "Mes prochains rendez-vous")
        self.assertContains(response, "Mes forfaits en cours")
