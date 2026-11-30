"""
Suites d'un paiement réussi, déclenchées une seule fois par le signal
payment_succeeded (cahier des charges, 10.1) : écriture au grand livre, reçu,
activation de ce qui a été payé, récompense de parrainage, notifications.
"""

from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment
from apps.payments.registry import get_handler
from apps.payments.signals import payment_refunded, payment_succeeded

from . import referral
from .models import LedgerEntry
from .receipts import issue_receipt, record_ledger


@receiver(payment_succeeded, dispatch_uid="finance_payment_succeeded")
def on_payment_succeeded(sender, payment: Payment, request=None, **kwargs):
    entry = record_ledger(payment)
    receipt = issue_receipt(payment, entry)

    handler = get_handler(payment.purpose)
    if handler.on_success:
        handler.on_success(payment)

    referral.maybe_reward_sponsor(payment)

    receipt_url = reverse("finance:receipt_detail", args=[receipt.number])
    notify(
        payment.payer,
        Notification.Kind.PAYMENT_SUCCEEDED,
        f"Paiement confirmé : {payment.amount:.0f} XAF",
        f"{payment.description}. Reçu n° {receipt.number}.",
        url=receipt_url,
    )
    if payment.beneficiary_id:
        notify(
            payment.beneficiary,
            Notification.Kind.PAYMENT_RECEIVED,
            f"Nouveau paiement reçu : {entry.net:.0f} XAF net",
            f"{payment.description} · payé par @{payment.payer.username}"
            + (" · démarrage offert, sans commission." if entry.franchise_applied else f" · commission {entry.commission:.0f} XAF."),
            url=receipt_url,
        )


@receiver(payment_refunded, dispatch_uid="finance_payment_refunded")
def on_payment_refunded(sender, payment: Payment, reason: str = "", request=None, **kwargs):
    LedgerEntry.objects.filter(payment=payment, refunded_at__isnull=True).update(refunded_at=timezone.now())
    referral.cancel_for_payment(payment)
    handler = get_handler(payment.purpose)
    if handler.on_refund:
        handler.on_refund(payment)
    receipt = getattr(payment, "receipt", None)
    notify(
        payment.payer,
        Notification.Kind.PAYMENT_REFUNDED,
        f"Remboursement de {payment.amount:.0f} XAF",
        reason or payment.description,
        url=reverse("finance:receipt_detail", args=[receipt.number]) if receipt else "",
    )
