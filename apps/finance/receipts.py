"""Grand livre et reçus numérotés MIT-AAAA-000123."""

from django.urls import reverse
from django.utils import timezone

from apps.core.qrcode import qr_svg
from apps.payments.models import Payment

from . import commission
from .models import LedgerEntry, PlatformSettings, Receipt


def record_ledger(payment: Payment) -> LedgerEntry:
    existing = LedgerEntry.objects.filter(payment=payment).first()
    if existing:
        return existing
    breakdown = commission.compute(payment)
    return LedgerEntry.objects.create(
        payment=payment,
        kind=LedgerEntry.Kind.PLATFORM if payment.beneficiary_id is None else LedgerEntry.Kind.SALE,
        beneficiary=payment.beneficiary,
        activity=payment.activity,
        gross=breakdown.gross,
        commission=breakdown.commission,
        net=breakdown.net,
        commission_rate=breakdown.rate,
        franchise_applied=breakdown.franchise,
    )


def next_receipt_number(year: int) -> str:
    """Numéro suivant de l'année. À appeler dans une transaction (verrou sur les paramètres)."""
    PlatformSettings.load()
    PlatformSettings.objects.select_for_update().get(pk=1)
    prefix = f"MIT-{year}-"
    last = (
        Receipt.objects.filter(number__startswith=prefix).order_by("-number").values_list("number", flat=True).first()
    )
    sequence = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{sequence:06d}"


def issue_receipt(payment: Payment, entry: LedgerEntry) -> Receipt:
    existing = Receipt.objects.filter(payment=payment).first()
    if existing:
        return existing
    issued_at = payment.paid_at or timezone.now()
    return Receipt.objects.create(
        number=next_receipt_number(issued_at.year),
        payment=payment,
        object_label=payment.description,
        amount=entry.gross,
        commission=entry.commission,
        net=entry.net,
        method_label=payment.get_method_display(),
        issued_at=issued_at,
    )


def verification_url(request, receipt: Receipt) -> str:
    path = reverse("finance:receipt_verify", args=[receipt.token])
    return request.build_absolute_uri(path) if request is not None else path


def receipt_qr_svg(request, receipt: Receipt) -> str:
    return qr_svg(verification_url(request, receipt), ecc="M", title=f"QR code de vérification du reçu {receipt.number}")
