from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.finance.models import LedgerEntry, Receipt
from apps.notifications.models import Notification
from apps.payments.models import Payment
from apps.payments.services import PaymentError, complete_payment, create_payment, refund_payment

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def make_payment(payer, amount=10000, **extra):
    defaults = {
        "purpose": Payment.Purpose.ORDER,
        "description": "Ballon de football taille 5",
        "return_url": "/mon-espace/",
    }
    defaults.update(extra)
    return create_payment(payer=payer, amount=amount, **defaults)


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class PaymentFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.payer = User.objects.create_user("acheteur", "acheteur@example.com", PASSWORD)
        self.seller = User.objects.create_user("vendeur", "vendeur@example.com", PASSWORD)
        self.client.force_login(self.payer)

    def pay(self, payment, method="mtn", phone="657 31 88 72", outcome="success"):
        self.client.post(reverse("payments:checkout", args=[payment.reference]), {"method": method, "phone": phone})
        return self.client.post(reverse("payments:gateway", args=[payment.reference]), {"outcome": outcome})

    def test_amount_is_rounded_to_the_unit(self):
        payment = make_payment(self.payer, amount="1234.5")
        self.assertEqual(payment.amount, 1235)
        self.assertTrue(payment.reference.startswith("PAY-"))

    def test_cannot_pay_your_own_offer(self):
        with self.assertRaises(PaymentError):
            make_payment(self.seller, beneficiary=self.seller, activity="seller")

    def test_checkout_is_private(self):
        payment = make_payment(self.payer)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("payments:checkout", args=[payment.reference])).status_code, 302)
        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(reverse("payments:checkout", args=[payment.reference])).status_code, 404)

    def test_mobile_money_requires_a_valid_cameroonian_number(self):
        payment = make_payment(self.payer)
        url = reverse("payments:checkout", args=[payment.reference])
        response = self.client.post(url, {"method": "orange", "phone": "123"})
        self.assertContains(response, "Numéro Mobile Money invalide", status_code=400)
        response = self.client.post(url, {"method": "orange", "phone": "+237 699 12 34 56"})
        self.assertRedirects(response, reverse("payments:gateway", args=[payment.reference]))
        payment.refresh_from_db()
        self.assertEqual(payment.phone, "699123456")
        self.assertEqual(payment.method, "orange")

    def test_card_needs_no_phone(self):
        payment = make_payment(self.payer)
        self.client.post(reverse("payments:checkout", args=[payment.reference]), {"method": "card", "phone": "x"})
        payment.refresh_from_db()
        self.assertEqual((payment.method, payment.phone), ("card", ""))

    def test_successful_payment_creates_receipt_ledger_and_notifications(self):
        payment = make_payment(self.payer, beneficiary=self.seller, activity="seller")
        response = self.pay(payment)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        receipt = Receipt.objects.get(payment=payment)
        year = datetime.now().year
        self.assertEqual(receipt.number, f"MIT-{year}-000001")
        self.assertRedirects(response, reverse("finance:receipt_detail", args=[receipt.number]))
        entry = LedgerEntry.objects.get(payment=payment)
        self.assertEqual((entry.gross, entry.kind), (10000, LedgerEntry.Kind.SALE))
        self.assertTrue(Notification.objects.filter(recipient=self.payer, kind="payment_succeeded").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.seller, kind="payment_received").exists())

    def test_effects_apply_only_once(self):
        payment = make_payment(self.payer)
        self.pay(payment)
        self.client.post(reverse("payments:gateway", args=[payment.reference]), {"outcome": "success"})
        complete_payment(payment, "success")
        complete_payment(payment, "failure")
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(LedgerEntry.objects.count(), 1)
        self.assertEqual(Notification.objects.filter(kind="payment_succeeded").count(), 1)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)

    def test_receipt_numbers_follow_each_other(self):
        for _ in range(3):
            self.pay(make_payment(self.payer))
        numbers = sorted(Receipt.objects.values_list("number", flat=True))
        year = datetime.now().year
        self.assertEqual(numbers, [f"MIT-{year}-00000{i}" for i in (1, 2, 3)])

    def test_failure_then_retry(self):
        payment = make_payment(self.payer)
        response = self.pay(payment, outcome="failure")
        self.assertRedirects(response, reverse("payments:checkout", args=[payment.reference]))
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.FAILED)
        self.assertFalse(Receipt.objects.exists())
        response = self.client.post(reverse("payments:retry", args=[payment.reference]))
        retry = Payment.objects.exclude(pk=payment.pk).get()
        self.assertRedirects(response, reverse("payments:checkout", args=[retry.reference]))
        self.assertEqual((retry.amount, retry.status), (payment.amount, Payment.Status.PENDING))

    def test_cancel_returns_to_the_origin(self):
        payment = make_payment(self.payer)
        response = self.pay(payment, outcome="cancel")
        self.assertRedirects(response, "/mon-espace/")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.CANCELLED)

    def test_gateway_requires_a_method(self):
        payment = make_payment(self.payer)
        response = self.client.get(reverse("payments:gateway", args=[payment.reference]))
        self.assertRedirects(response, reverse("payments:checkout", args=[payment.reference]))

    @override_settings(MITRUN_PAYMENT_SIMULATION=False)
    def test_simulation_disabled_outside_development(self):
        payment = make_payment(self.payer)
        response = self.client.get(reverse("payments:checkout", args=[payment.reference]))
        self.assertContains(response, "Paiement en ligne indisponible")
        self.assertEqual(self.client.get(reverse("payments:gateway", args=[payment.reference])).status_code, 404)

    def test_refund_marks_ledger_and_receipt(self):
        payment = make_payment(self.payer, beneficiary=self.seller, activity="seller")
        self.pay(payment)
        payment.refresh_from_db()
        refund_payment(payment, "Commande annulée par le vendeur")
        refund_payment(payment, "Deuxième clic")
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.REFUNDED)
        self.assertIsNotNone(LedgerEntry.objects.get(payment=payment).refunded_at)
        self.assertTrue(Receipt.objects.get(payment=payment).is_refunded)
        self.assertEqual(Notification.objects.filter(kind="payment_refunded").count(), 1)

    def test_only_succeeded_payments_can_be_refunded(self):
        with self.assertRaises(PaymentError):
            refund_payment(make_payment(self.payer), "Pas encore payé")

    def test_audit_log_records_payments(self):
        from apps.core.models import AuditLog

        self.pay(make_payment(self.payer))
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.PAYMENT, actor=self.payer).exists())
