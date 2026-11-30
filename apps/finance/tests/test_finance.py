from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.finance import options, referral
from apps.finance.commission import compute
from apps.finance.models import (
    BoostSubscription,
    LedgerEntry,
    PlatformSettings,
    ProClick,
    Receipt,
    ReferralReward,
    VerificationRequest,
)
from apps.finance.visits import record_visit, unique_visits
from apps.notifications.models import Notification
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment, create_payment, refund_payment
from apps.professional_profiles.models import CoachProfile, SellerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def paid(payer, amount=10000, **extra):
    """Crée un paiement et le règle (passerelle simulée)."""
    defaults = {"purpose": Payment.Purpose.ORDER, "description": "Achat de test"}
    defaults.update(extra)
    payment = create_payment(payer=payer, amount=amount, **defaults)
    choose_method(payment, "mtn", "657318872")
    return complete_payment(payment, "success")


def visit(owner, kind, target_id, visitor):
    request = RequestFactory().get("/")
    request.user = visitor
    return record_visit(request, kind, target_id, owner)


class CommissionTests(TestCase):
    def setUp(self):
        self.buyer = User.objects.create_user("client", "client@example.com", PASSWORD)
        self.seller = User.objects.create_user("vendeur", "vendeur@example.com", PASSWORD)
        self.coach = User.objects.create_user("coach", "coach@example.com", PASSWORD)

    def test_platform_services_go_entirely_to_mitrun(self):
        breakdown = compute(Payment(amount=2500, purpose="booster"))
        self.assertEqual((breakdown.commission, breakdown.net), (2500, 0))

    def test_shop_has_ten_free_sales_then_five_percent(self):
        for _ in range(10):
            entry = LedgerEntry.objects.get(payment=paid(self.buyer, 12500, beneficiary=self.seller, activity="seller"))
            self.assertEqual((entry.commission, entry.franchise_applied), (0, True))
        eleventh = LedgerEntry.objects.get(payment=paid(self.buyer, 12500, beneficiary=self.seller, activity="seller"))
        self.assertEqual(eleventh.commission, 625)
        self.assertEqual(eleventh.net, 11875)
        self.assertFalse(eleventh.franchise_applied)

    def test_commission_is_rounded_to_the_unit(self):
        PlatformSettings.objects.update_or_create(pk=1, defaults={"shop_free_sales": 0})
        entry = LedgerEntry.objects.get(payment=paid(self.buyer, 1010, beneficiary=self.seller, activity="seller"))
        self.assertEqual(entry.commission, 51)  # 50,5 arrondi à 51

    def test_coach_franchise_until_seven_unique_visits(self):
        entry = LedgerEntry.objects.get(payment=paid(self.buyer, 20000, beneficiary=self.coach, activity="coach"))
        self.assertEqual(entry.commission, 0)
        for i in range(7):
            visitor = User.objects.create_user(f"visiteur{i}", f"v{i}@example.com", PASSWORD)
            visit(self.coach, ProClick.Kind.COACH, self.coach.pk, visitor)
        entry = LedgerEntry.objects.get(payment=paid(self.buyer, 20000, beneficiary=self.coach, activity="coach"))
        self.assertEqual(entry.commission, 1000)

    def test_facility_franchise_is_per_space(self):
        manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        for i in range(7):
            visitor = User.objects.create_user(f"vis{i}", f"vis{i}@example.com", PASSWORD)
            visit(manager, ProClick.Kind.FACILITY, 1, visitor)
        busy = LedgerEntry.objects.get(
            payment=paid(self.buyer, 8000, beneficiary=manager, activity="facility_manager", franchise_object_id=1)
        )
        new_space = LedgerEntry.objects.get(
            payment=paid(self.buyer, 8000, beneficiary=manager, activity="facility_manager", franchise_object_id=2)
        )
        self.assertEqual((busy.commission, new_space.commission), (400, 0))

    def test_commission_rate_is_editable_without_code(self):
        PlatformSettings.objects.update_or_create(pk=1, defaults={"commission_rate": Decimal("10"), "shop_free_sales": 0})
        entry = LedgerEntry.objects.get(payment=paid(self.buyer, 10000, beneficiary=self.seller, activity="seller"))
        self.assertEqual(entry.commission, 1000)


class VisitTests(TestCase):
    def setUp(self):
        self.coach = User.objects.create_user("coach", "coach@example.com", PASSWORD)
        self.fan = User.objects.create_user("fan", "fan@example.com", PASSWORD)

    def test_unique_visits_and_own_visits(self):
        self.assertTrue(visit(self.coach, "coach", self.coach.pk, self.fan))
        self.assertFalse(visit(self.coach, "coach", self.coach.pk, self.fan))
        self.assertFalse(visit(self.coach, "coach", self.coach.pk, self.coach))
        self.assertEqual(unique_visits("coach", self.coach.pk), 1)

    def test_coach_profile_visits_are_counted(self):
        CoachProfile.objects.create(user=self.coach, discipline="football")
        self.client.get(reverse("profiles:detail", args=["coach"]))
        self.client.get(reverse("profiles:detail", args=["coach"]))
        self.client.force_login(self.fan)
        self.client.get(reverse("profiles:detail", args=["coach"]))
        self.client.force_login(self.coach)
        self.client.get(reverse("profiles:detail", args=["coach"]))
        self.assertEqual(unique_visits("coach", self.coach.pk), 2)

    def test_regular_members_are_not_tracked(self):
        self.client.get(reverse("profiles:detail", args=["fan"]))
        self.assertFalse(ProClick.objects.exists())


class ReceiptAccessTests(TestCase):
    def setUp(self):
        cache.clear()
        self.buyer = User.objects.create_user("client", "client@example.com", PASSWORD)
        self.seller = User.objects.create_user("vendeur", "vendeur@example.com", PASSWORD)
        self.stranger = User.objects.create_user("curieux", "curieux@example.com", PASSWORD)
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        PlatformSettings.objects.update_or_create(pk=1, defaults={"shop_free_sales": 0})
        self.payment = paid(self.buyer, 12500, beneficiary=self.seller, activity="seller")
        self.receipt = Receipt.objects.get(payment=self.payment)
        self.url = reverse("finance:receipt_detail", args=[self.receipt.number])

    def test_payer_sees_receipt_without_commission(self):
        self.client.force_login(self.buyer)
        response = self.client.get(self.url)
        self.assertContains(response, self.receipt.number)
        self.assertContains(response, "<svg")
        self.assertNotContains(response, "Commission MITRUN")

    def test_pro_and_staff_see_commission_and_net(self):
        for user in (self.seller, self.staff):
            self.client.force_login(user)
            response = self.client.get(self.url)
            self.assertContains(response, "Commission MITRUN")
            self.assertContains(response, "Net pour le pro")

    def test_other_members_cannot_see_the_receipt(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_receipt_list_shows_both_sides(self):
        self.client.force_login(self.seller)
        response = self.client.get(reverse("finance:my_receipts"))
        self.assertContains(response, self.receipt.number)
        self.assertContains(response, "reçu de @client")

    def test_download_is_a_standalone_file(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("finance:receipt_download", args=[self.receipt.number]))
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertContains(response, "<style>")
        self.assertContains(response, self.receipt.number)

    def test_public_verification_by_token(self):
        response = self.client.get(reverse("finance:receipt_verify", args=[self.receipt.token]))
        self.assertContains(response, "Reçu authentique")
        self.assertNotContains(response, "Commission")
        self.assertNotContains(response, "client@example.com")
        missing = self.client.get(reverse("finance:receipt_verify", args=["0" * 32]))
        self.assertContains(missing, "Reçu introuvable", status_code=404)

    def test_lookup_with_number_and_code(self):
        url = reverse("finance:receipt_lookup")
        response = self.client.get(url, {"number": self.receipt.number.lower(), "code": self.receipt.verification_code})
        self.assertRedirects(response, reverse("finance:receipt_verify", args=[self.receipt.token]))
        response = self.client.get(url, {"number": self.receipt.number, "code": "ZZZZZZZZ"})
        self.assertContains(response, "Aucun reçu ne correspond")

    def test_refunded_receipt_is_flagged_on_verification(self):
        refund_payment(self.payment, "Annulation")
        response = self.client.get(reverse("finance:receipt_verify", args=[self.receipt.token]))
        self.assertContains(response, "paiement remboursé")


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class BoosterTests(TestCase):
    def setUp(self):
        cache.clear()
        self.pro = User.objects.create_user("vendeur", "vendeur@example.com", PASSWORD)
        SellerProfile.objects.create(user=self.pro, business_name="Sport Market")
        self.client.force_login(self.pro)

    def buy(self):
        response = self.client.post(reverse("finance:booster_buy"))
        payment = Payment.objects.filter(purpose="booster").latest("created_at")
        self.assertRedirects(response, reverse("payments:checkout", args=[payment.reference]), fetch_redirect_response=False)
        choose_method(payment, "card")
        return complete_payment(payment, "success")

    def test_members_without_pro_activity_are_redirected(self):
        member = User.objects.create_user("membre", "membre@example.com", PASSWORD)
        self.client.force_login(member)
        self.assertRedirects(self.client.get(reverse("finance:pro_options")), reverse("pro:apply"))
        self.assertRedirects(self.client.post(reverse("finance:booster_buy")), reverse("pro:apply"))

    def test_booster_is_activated_on_payment(self):
        payment = self.buy()
        self.assertEqual(payment.amount, 2500)
        boost = BoostSubscription.objects.get(payment=payment)
        self.assertAlmostEqual((boost.ends_at - boost.starts_at).days, 30)
        self.assertTrue(options.is_boosted(self.pro))
        self.assertTrue(Notification.objects.filter(recipient=self.pro, kind="booster_activated").exists())
        entry = LedgerEntry.objects.get(payment=payment)
        self.assertEqual(entry.kind, LedgerEntry.Kind.PLATFORM)

    def test_boosters_add_up(self):
        first = BoostSubscription.objects.get(payment=self.buy())
        second = BoostSubscription.objects.get(payment=self.buy())
        self.assertEqual(second.starts_at, first.ends_at)
        self.assertEqual(options.boost_end(self.pro), second.ends_at)

    def test_refunded_booster_is_cancelled(self):
        payment = self.buy()
        refund_payment(payment, "Geste commercial")
        self.assertFalse(options.is_boosted(self.pro))

    def test_options_page(self):
        self.buy()
        response = self.client.get(reverse("finance:pro_options"))
        self.assertContains(response, "Prolonger de 30 jours")
        self.assertContains(response, "Badge Vérifié")


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class VerificationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.pro = User.objects.create_user("coach", "coach@example.com", PASSWORD)
        CoachProfile.objects.create(user=self.pro, discipline="football")
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.client.force_login(self.pro)

    def request_and_pay(self):
        self.client.post(reverse("finance:verification_request"))
        verification = VerificationRequest.objects.latest("created_at")
        choose_method(verification.payment, "orange", "699123456")
        complete_payment(verification.payment, "success")
        verification.refresh_from_db()
        return verification

    def test_paid_request_waits_for_the_team(self):
        verification = self.request_and_pay()
        self.assertEqual(verification.status, VerificationRequest.Status.PENDING)
        self.assertEqual(verification.payment.amount, 1250)
        self.assertFalse(options.is_verified(self.pro))
        self.assertTrue(Notification.objects.filter(recipient=self.staff, kind="verification_request").exists())

    def test_only_one_open_request(self):
        self.request_and_pay()
        response = self.client.post(reverse("finance:verification_request"))
        self.assertRedirects(response, reverse("finance:pro_options"))
        self.assertEqual(VerificationRequest.objects.count(), 1)

    def test_unpaid_request_is_resumed(self):
        self.client.post(reverse("finance:verification_request"))
        self.client.post(reverse("finance:verification_request"))
        self.assertEqual(VerificationRequest.objects.count(), 1)
        self.assertEqual(Payment.objects.filter(purpose="verification").count(), 1)

    def test_approval_grants_the_badge_for_a_month(self):
        verification = self.request_and_pay()
        self.client.force_login(self.staff)
        self.client.post(reverse("finance:certification_decision", args=[verification.pk]), {"decision": "approve"})
        verification.refresh_from_db()
        self.assertEqual(verification.status, VerificationRequest.Status.APPROVED)
        self.assertTrue(options.is_verified(self.pro))
        self.assertEqual((verification.ends_at - verification.starts_at).days, 30)
        profile = self.client.get(reverse("profiles:detail", args=["coach"]))
        self.assertContains(profile, "badge--verified profile-head__badge")

    def test_refusal_refunds_the_pro(self):
        verification = self.request_and_pay()
        self.client.force_login(self.staff)
        url = reverse("finance:certification_decision", args=[verification.pk])
        self.client.post(url, {"decision": "reject", "message": ""})
        verification.refresh_from_db()
        self.assertEqual(verification.status, VerificationRequest.Status.PENDING)
        self.client.post(url, {"decision": "reject", "message": "Photo de profil absente."})
        verification.refresh_from_db()
        self.assertEqual(verification.status, VerificationRequest.Status.REJECTED)
        self.assertEqual(verification.payment.status, Payment.Status.REFUNDED)
        self.assertTrue(Notification.objects.filter(recipient=self.pro, kind="verified_rejected").exists())

    def test_certifications_page_is_staff_only(self):
        self.assertEqual(self.client.get(reverse("finance:certifications")).status_code, 403)
        self.request_and_pay()
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("finance:certifications")), "@coach")


class ReferralTests(TestCase):
    def setUp(self):
        cache.clear()
        self.sponsor = User.objects.create_user("parrain", "parrain@example.com", PASSWORD)
        self.referee = User.objects.create_user("filleul", "filleul@example.com", PASSWORD, referred_by=self.sponsor)

    def test_reward_on_first_transaction_only(self):
        paid(self.referee, 10000)
        paid(self.referee, 90000)
        reward = ReferralReward.objects.get()
        self.assertEqual((reward.sponsor, reward.amount, reward.status), (self.sponsor, 200, "available"))
        self.assertTrue(Notification.objects.filter(recipient=self.sponsor, kind="referral_reward").exists())

    def test_reward_is_capped(self):
        paid(self.referee, 5_000_000)
        self.assertEqual(ReferralReward.objects.get().amount, 50000)

    def test_no_reward_without_sponsor(self):
        loner = User.objects.create_user("solo", "solo@example.com", PASSWORD)
        paid(loner, 10000)
        self.assertFalse(ReferralReward.objects.exists())

    def test_refund_cancels_an_unpaid_reward(self):
        payment = paid(self.referee, 10000)
        refund_payment(payment, "Annulation")
        self.assertEqual(ReferralReward.objects.get().status, ReferralReward.Status.CANCELLED)

    def test_payout_with_valid_number(self):
        paid(self.referee, 10000)
        self.client.force_login(self.sponsor)
        response = self.client.post(reverse("finance:referral"), {"method": "mtn", "phone": "+237 677 00 11 22"})
        self.assertRedirects(response, reverse("finance:referral"))
        reward = ReferralReward.objects.get()
        self.assertEqual(reward.status, ReferralReward.Status.PAID)
        self.assertTrue(reward.payout_reference.startswith("PAR-"))
        self.assertEqual(reward.payout_phone, "677001122")
        self.assertTrue(Notification.objects.filter(recipient=self.sponsor, kind="referral_paid").exists())

    def test_payout_rejects_invalid_numbers(self):
        paid(self.referee, 10000)
        self.client.force_login(self.sponsor)
        for phone in ("512345678", "65731887", "abcdefghi"):
            with self.subTest(phone=phone):
                response = self.client.post(reverse("finance:referral"), {"method": "orange", "phone": phone})
                self.assertContains(response, "Numéro Mobile Money invalide", status_code=400)
        self.assertEqual(ReferralReward.objects.get().status, ReferralReward.Status.AVAILABLE)

    def test_payout_refused_when_referee_is_inactive(self):
        paid(self.referee, 10000)
        User.objects.filter(pk=self.referee.pk).update(is_active=False)
        result = referral.request_payout(self.sponsor, "mtn", "677001122")
        self.assertEqual(len(result["refused"]), 1)
        reward = ReferralReward.objects.get()
        self.assertEqual(reward.status, ReferralReward.Status.REFUSED)
        self.assertIn("plus actif", reward.refusal_reason)

    def test_referral_page(self):
        self.client.force_login(self.sponsor)
        response = self.client.get(reverse("finance:referral"))
        self.assertContains(response, self.sponsor.referral_code)
        self.assertContains(response, "@filleul")


class PlatformSettingsTests(TestCase):
    def test_singleton_with_spec_defaults(self):
        platform = PlatformSettings.load()
        self.assertEqual(PlatformSettings.load().pk, platform.pk)
        self.assertEqual(
            (platform.commission_rate, platform.shop_free_sales, platform.coach_free_visits, platform.facility_free_visits),
            (Decimal("5.00"), 10, 7, 7),
        )
        self.assertEqual((platform.booster_price, platform.verified_price, platform.referral_cap), (2500, 1250, 50000))
        self.assertEqual((platform.referral_rate, platform.month_days), (Decimal("2.00"), 30))
        PlatformSettings(commission_rate=Decimal("6")).save()
        self.assertEqual(PlatformSettings.objects.count(), 1)

    def test_expired_boost_is_not_active(self):
        pro = User.objects.create_user("vieux", "vieux@example.com", PASSWORD)
        payment = paid(pro, 2500, purpose=Payment.Purpose.BOOSTER, description="Booster")
        BoostSubscription.objects.filter(payment=payment).update(
            starts_at=timezone.now() - timedelta(days=40), ends_at=timezone.now() - timedelta(days=10)
        )
        self.assertFalse(options.is_boosted(pro))
        self.assertIsNone(options.boost_end(pro))
