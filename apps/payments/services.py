"""
Parcours de paiement (simulé) :

1. create_payment()   — l'application qui vend crée le paiement en attente ;
2. choose_method()    — le membre choisit MTN Mobile Money, Orange Money ou la carte ;
3. complete_payment() — la passerelle simulée répond « réussi », « échoué » ou « annulé ».

Au succès, le signal payment_succeeded est envoyé une seule fois, dans la
même transaction que le changement de statut (RG16).
"""

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.core.money import to_xaf

from .models import Payment
from .registry import get_handler
from .signals import payment_refunded, payment_succeeded


class PaymentError(Exception):
    pass


def simulation_enabled() -> bool:
    return bool(getattr(settings, "MITRUN_PAYMENT_SIMULATION", False))


def create_payment(
    *,
    payer,
    purpose: str,
    amount,
    description: str,
    beneficiary=None,
    activity: str = "",
    target=None,
    franchise_object_id=None,
    return_url: str = "",
) -> Payment:
    amount = to_xaf(amount)
    if amount < 1:
        raise PaymentError("Le montant doit être d'au moins 1 XAF.")
    if beneficiary is not None and beneficiary.pk == payer.pk:
        raise PaymentError("Vous ne pouvez pas payer votre propre offre.")
    payment = Payment(
        payer=payer,
        beneficiary=beneficiary,
        activity=activity,
        purpose=purpose,
        description=description[:200],
        amount=amount,
        franchise_object_id=franchise_object_id,
        return_url=return_url if return_url.startswith("/") and not return_url.startswith("//") else "",
    )
    if target is not None:
        payment.content_type = ContentType.objects.get_for_model(target)
        payment.object_id = target.pk
    payment.save()
    return payment


def checkout_url(payment: Payment) -> str:
    return reverse("payments:checkout", args=[payment.reference])


def choose_method(payment: Payment, method: str, phone: str = "") -> Payment:
    if not payment.is_pending:
        raise PaymentError("Ce paiement n'est plus modifiable.")
    if method not in Payment.Method.values:
        raise PaymentError("Moyen de paiement inconnu.")
    payment.method = method
    payment.phone = phone if method in (Payment.Method.MTN, Payment.Method.ORANGE) else ""
    payment.save(update_fields=["method", "phone"])
    return payment


def complete_payment(payment: Payment, outcome: str, request=None) -> Payment:
    """
    Applique la réponse de la passerelle. Un paiement déjà clôturé n'est jamais
    traité une seconde fois : un double clic ou un rejeu ne fait rien (RG16).
    """
    if outcome not in ("success", "failure", "cancel"):
        raise PaymentError("Réponse de passerelle inconnue.")
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if not locked.is_pending:
            return locked
        if outcome == "success" and not locked.method:
            raise PaymentError("Choisissez d'abord un moyen de paiement.")
        now = timezone.now()
        if outcome == "success":
            locked.status = Payment.Status.SUCCEEDED
            locked.paid_at = now
        elif outcome == "failure":
            locked.status = Payment.Status.FAILED
        else:
            locked.status = Payment.Status.CANCELLED
        locked.closed_at = now
        locked.save(update_fields=["status", "paid_at", "closed_at"])

        audit(
            AuditLog.Action.PAYMENT,
            request=request,
            actor=locked.payer,
            target=locked,
            message=f"{locked.get_status_display()} · {locked.amount} XAF",
            purpose=locked.purpose,
            method=locked.method,
        )
        if outcome == "success":
            payment_succeeded.send(sender=Payment, payment=locked, request=request)
        elif outcome == "cancel":
            handler = get_handler(locked.purpose)
            if handler.on_cancel:
                handler.on_cancel(locked)
    return locked


def refund_payment(payment: Payment, reason: str, request=None, actor=None) -> Payment:
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status == Payment.Status.REFUNDED:
            return locked
        if locked.status != Payment.Status.SUCCEEDED:
            raise PaymentError("Seul un paiement réussi peut être remboursé.")
        locked.status = Payment.Status.REFUNDED
        locked.refunded_at = timezone.now()
        locked.refund_reason = reason[:255]
        locked.save(update_fields=["status", "refunded_at", "refund_reason"])
        audit(
            AuditLog.Action.PAYMENT,
            request=request,
            actor=actor or locked.payer,
            target=locked,
            message=f"Remboursé · {locked.amount} XAF",
            reason=reason,
        )
        payment_refunded.send(sender=Payment, payment=locked, reason=reason, request=request)
    return locked


def retry_payment(payment: Payment) -> Payment:
    """Nouveau paiement identique après un échec ou une annulation."""
    if payment.status not in (Payment.Status.FAILED, Payment.Status.CANCELLED):
        raise PaymentError("Ce paiement ne peut pas être relancé.")
    with transaction.atomic():
        new_payment = _create_retry(payment)
        # L'objet payé (commande, réservation, souscription) pointe vers son
        # paiement : il suit désormais le nouveau, sinon le succès ne l'activerait pas.
        target = payment.target
        if target is not None and getattr(target, "payment_id", None) == payment.pk:
            type(target).objects.filter(pk=target.pk).update(payment=new_payment)
    return new_payment


def _create_retry(payment: Payment) -> Payment:
    return create_payment(
        payer=payment.payer,
        purpose=payment.purpose,
        amount=payment.amount,
        description=payment.description,
        beneficiary=payment.beneficiary,
        activity=payment.activity,
        target=payment.target,
        franchise_object_id=payment.franchise_object_id,
        return_url=payment.return_url,
    )
