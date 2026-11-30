"""Numéros Mobile Money camerounais : 9 chiffres commençant par 6 (indicatif +237 facultatif)."""

import re

from django.core.exceptions import ValidationError

CM_MOBILE_RE = re.compile(r"^6\d{8}$")


def normalize_cm_mobile(value: str) -> str:
    """Renvoie le numéro sur 9 chiffres (« 657318872 ») ou lève ValidationError."""
    digits = re.sub(r"[\s.\-()]", "", value or "")
    if digits.startswith("+"):
        digits = digits[1:]
    if digits.startswith("00237"):
        digits = digits[5:]
    elif digits.startswith("237") and len(digits) == 12:
        digits = digits[3:]
    if not CM_MOBILE_RE.match(digits):
        raise ValidationError(
            "Numéro Mobile Money invalide : 9 chiffres commençant par 6 (ex. 657 31 88 72).",
            code="invalid_cm_mobile",
        )
    return digits


def format_cm_mobile(digits: str) -> str:
    """657318872 -> « 657 31 88 72 »."""
    if len(digits) != 9:
        return digits
    return f"{digits[:3]} {digits[3:5]} {digits[5:7]} {digits[7:]}"
