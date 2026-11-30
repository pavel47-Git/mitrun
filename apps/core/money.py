"""Montants en francs CFA (XAF) : décimaux arrondis à l'unité."""

from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0")


def to_xaf(value) -> Decimal:
    """Convertit en montant XAF arrondi à l'unité (arrondi commercial)."""
    if value is None:
        return ZERO
    return Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def percent_of(amount, rate) -> Decimal:
    """rate % de amount, arrondi à l'unité. percent_of(12500, 5) -> 625."""
    return to_xaf(Decimal(str(amount)) * Decimal(str(rate)) / Decimal("100"))
