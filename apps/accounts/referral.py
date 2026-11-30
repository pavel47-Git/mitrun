"""Génération des codes de parrainage (8 caractères, sans caractères ambigus)."""

import secrets

REFERRAL_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
REFERRAL_CODE_LENGTH = 8


def generate_referral_code() -> str:
    return "".join(secrets.choice(REFERRAL_ALPHABET) for _ in range(REFERRAL_CODE_LENGTH))


def normalize_referral_code(value: str) -> str:
    return (value or "").strip().upper()
