from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.facilities.models import Facility
from apps.finance.models import LedgerEntry
from apps.notifications.models import Notification
from apps.offers import services
from apps.offers.models import Offer, OfferPurchase
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment, refund_payment
from apps.professional_profiles.models import CoachProfile, FacilityManagerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def pay(purchase):
    choose_method(purchase.payment, "mtn", "657318872")
    complete_payment(purchase.payment, "success")
    purchase.refresh_from_db()
    return purchase


def coach_offer(owner, **extra):
    data = {
        "activity": "coach",
        "kind": "session_pack",
        "title": "10 séances de préparation physique",
        "description": "Séances individuelles en plein air.",
        "price": 50000,
        "sessions": 10,
        "validity_days": 60,
    }
    data.update(extra)
    return Offer.objects.create(owner=owner, **data)


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class SubscriptionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.coach = User.objects.create_user("coachpaul", "paul@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="fitness")
        self.member = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)
        self.offer = coach_offer(self.coach)

    def test_subscription_is_activated_on_payment(self):
        purchase = services.start_subscription(self.offer, self.member)
        self.assertEqual(purchase.status, OfferPurchase.Status.PENDING)
        self.assertEqual((purchase.payment.amount, purchase.payment.beneficiary), (50000, self.coach))
        pay(purchase)
        self.assertEqual(purchase.status, OfferPurchase.Status.ACTIVE)
        self.assertEqual((purchase.sessions_total, purchase.sessions_remaining), (10, 10))
        self.assertEqual((purchase.ends_at - purchase.starts_at).days, 60)
        self.assertTrue(Notification.objects.filter(recipient=self.coach, kind="subscription_new").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.member, kind="subscription_activated").exists())
        self.assertEqual(LedgerEntry.objects.get(payment=purchase.payment).activity, "coach")

    def test_pro_cannot_subscribe_to_own_offer(self):
        with self.assertRaises(services.OfferError):
            services.start_subscription(self.offer, self.coach)

    def test_withdrawn_offer_cannot_be_bought(self):
        services.toggle_offer(self.offer, self.coach)
        with self.assertRaises(services.OfferError):
            services.start_subscription(self.offer, self.member)

    def test_renewal_starts_after_current_subscription(self):
        first = pay(services.start_subscription(self.offer, self.member))
        second = pay(services.start_subscription(self.offer, self.member))
        self.assertEqual(second.starts_at, first.ends_at)

    def test_monthly_subscription_has_no_sessions(self):
        monthly = coach_offer(self.coach, kind="monthly", title="Coaching illimité", sessions=None, validity_days=30)
        purchase = pay(services.start_subscription(monthly, self.member))
        self.assertIsNone(purchase.sessions_remaining)
        with self.assertRaises(services.OfferError):
            services.use_session(purchase, self.coach)

    def test_sessions_are_counted_down_by_the_pro(self):
        offer = coach_offer(self.coach, sessions=2)
        purchase = pay(services.start_subscription(offer, self.member))
        intruder = User.objects.create_user("intrus", "intrus@example.com", PASSWORD)
        with self.assertRaises(services.OfferError):
            services.use_session(purchase, intruder)
        services.use_session(purchase, self.coach)
        purchase = services.use_session(purchase, self.coach)
        self.assertEqual((purchase.sessions_remaining, purchase.status), (0, OfferPurchase.Status.EXHAUSTED))
        with self.assertRaises(services.OfferError):
            services.use_session(purchase, self.coach)
        self.assertEqual(Notification.objects.filter(recipient=self.member, kind="session_used").count(), 2)

    def test_failed_payment_cancels_and_refund_marks_purchase(self):
        purchase = services.start_subscription(self.offer, self.member)
        choose_method(purchase.payment, "card")
        complete_payment(purchase.payment, "cancel")
        purchase.refresh_from_db()
        self.assertEqual(purchase.status, OfferPurchase.Status.CANCELLED)
        paid = pay(services.start_subscription(self.offer, self.member))
        refund_payment(paid.payment, "Geste commercial")
        paid.refresh_from_db()
        self.assertEqual(paid.status, OfferPurchase.Status.REFUNDED)

    def test_expired_subscriptions(self):
        purchase = pay(services.start_subscription(self.offer, self.member))
        OfferPurchase.objects.filter(pk=purchase.pk).update(ends_at=timezone.now() - timedelta(minutes=1))
        services.expire_subscriptions()
        purchase.refresh_from_db()
        self.assertEqual(purchase.status, OfferPurchase.Status.EXPIRED)

    def test_subscribe_view_and_member_pages(self):
        self.client.force_login(self.member)
        response = self.client.post(reverse("offers:subscribe", args=[self.offer.pk]))
        purchase = OfferPurchase.objects.get()
        self.assertRedirects(response, reverse("payments:checkout", args=[purchase.payment.reference]), fetch_redirect_response=False)
        pay(purchase)
        response = self.client.get(reverse("offers:my_subscriptions"))
        self.assertContains(response, "10 séances de préparation physique")
        self.assertContains(response, "séances restantes sur 10")
        self.assertContains(self.client.get(self.offer.get_absolute_url()), "Renouveler")

    def test_pro_page_lists_subscribers_and_counts_sessions(self):
        purchase = pay(services.start_subscription(self.offer, self.member))
        self.client.force_login(self.coach)
        response = self.client.get(reverse("offers:mine"))
        self.assertContains(response, "Décompter une séance")
        self.assertEqual(response.context["offers"][0].active_subscribers, 1)
        self.client.post(reverse("offers:use_session", args=[purchase.pk]))
        purchase.refresh_from_db()
        self.assertEqual(purchase.sessions_remaining, 9)


class OfferCatalogTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user("coachpaul", "paul@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="fitness")
        self.manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=self.manager, structure_name="Arena")
        self.facility = Facility.objects.create(
            manager=self.manager, name="Salle Fitness Bastos", kind="gym", description="x", address="x",
            city="Yaoundé", capacity=40, hourly_price=5000, status="published",
        )
        self.coach_offer = coach_offer(self.coach)
        self.space_offer = Offer.objects.create(
            owner=self.manager, activity="facility_manager", kind="monthly", facility=self.facility,
            title="Accès salle 30 jours", description="Accès libre.", price=15000, validity_days=30,
        )

    def test_list_filter_coach_or_space(self):
        response = self.client.get(reverse("offers:list"), {"pour": "coach"})
        self.assertContains(response, "10 séances de préparation physique")
        self.assertNotContains(response, "Accès salle 30 jours")
        response = self.client.get(reverse("offers:list"), {"pour": "espace"})
        self.assertContains(response, "Accès salle 30 jours")
        self.assertNotContains(response, "10 séances de préparation physique")

    def test_offers_of_suspended_pros_are_hidden(self):
        CoachProfile.objects.filter(user=self.coach).update(is_active=False)
        response = self.client.get(reverse("offers:list"))
        self.assertNotContains(response, "10 séances de préparation physique")
        self.assertEqual(self.client.get(self.coach_offer.get_absolute_url()).status_code, 404)

    def test_withdrawn_offer_is_visible_to_its_owner_only(self):
        services.toggle_offer(self.coach_offer, self.coach)
        self.assertEqual(self.client.get(self.coach_offer.get_absolute_url()).status_code, 404)
        self.client.force_login(self.coach)
        self.assertContains(self.client.get(self.coach_offer.get_absolute_url()), "Offre retirée")

    def test_offers_appear_on_coach_profile_and_facility_page(self):
        self.assertContains(self.client.get(reverse("profiles:detail", args=["coachpaul"])), "Forfaits et abonnements")
        response = self.client.get(self.facility.get_absolute_url())
        self.assertContains(response, "Accès salle 30 jours")


class OfferFormTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user("coachpaul", "paul@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.coach, discipline="fitness")
        self.client.force_login(self.coach)

    def data(self, **extra):
        data = {"activity": "coach", "kind": "session_pack", "title": "Forfait 5 séances", "description": "Séances.",
                "price": 20000, "sessions": 5, "validity_days": 30}
        data.update(extra)
        return data

    def test_create_offer(self):
        response = self.client.post(reverse("offers:create"), self.data())
        self.assertRedirects(response, reverse("offers:mine"))
        offer = Offer.objects.get()
        self.assertEqual((offer.owner, offer.is_active, offer.sessions), (self.coach, True, 5))

    def test_minimum_price(self):
        response = self.client.post(reverse("offers:create"), self.data(price=50))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Offer.objects.exists())

    def test_coach_cannot_create_a_package(self):
        response = self.client.post(reverse("offers:create"), self.data(kind="package"))
        self.assertContains(response, "tu peux proposer")
        self.assertFalse(Offer.objects.exists())

    def test_session_pack_needs_sessions(self):
        response = self.client.post(reverse("offers:create"), self.data(sessions=""))
        self.assertContains(response, "nombre de séances")

    def test_space_offer_needs_one_of_my_spaces(self):
        FacilityManagerProfile.objects.create(user=self.coach, structure_name="Arena")
        response = self.client.post(reverse("offers:create"), self.data(activity="facility_manager", kind="monthly"))
        self.assertContains(response, "Choisis l&#x27;espace")

    def test_members_without_pro_activity_cannot_create(self):
        member = User.objects.create_user("membre", "membre@example.com", PASSWORD)
        self.client.force_login(member)
        self.assertRedirects(self.client.get(reverse("offers:create")), reverse("pro:apply"))

    def test_toggle_in_one_click(self):
        offer = coach_offer(self.coach)
        self.client.post(reverse("offers:toggle", args=[offer.pk]))
        offer.refresh_from_db()
        self.assertFalse(offer.is_active)
        other = User.objects.create_user("autre", "autre@example.com", PASSWORD)
        CoachProfile.objects.create(user=other, discipline="boxe")
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse("offers:toggle", args=[offer.pk])).status_code, 404)

    def test_monthly_offer_ignores_sessions(self):
        self.client.post(reverse("offers:create"), self.data(kind="monthly", sessions=12))
        self.assertIsNone(Offer.objects.get().sessions)
        self.assertEqual(Payment.objects.count(), 0)
