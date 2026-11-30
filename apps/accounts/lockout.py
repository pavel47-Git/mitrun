"""Verrouillage de connexion après plusieurs échecs (RG02)."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import LoginThrottle


def normalize_identifier(value: str) -> str:
    return (value or "").strip().lower()[:254]


def _lock_delay() -> timedelta:
    return timedelta(minutes=settings.MITRUN_LOGIN_LOCK_MINUTES)


def locked_until(identifier: str):
    """Date de fin du blocage, ou None si l'identifiant n'est pas bloqué."""
    key = normalize_identifier(identifier)
    if not key:
        return None
    throttle = LoginThrottle.objects.filter(identifier=key).only("locked_until").first()
    if throttle and throttle.locked_until and throttle.locked_until > timezone.now():
        return throttle.locked_until
    return None


def register_failure(identifier: str):
    """Compte un échec. Renvoie la date de fin du blocage si l'identifiant vient d'être bloqué."""
    key = normalize_identifier(identifier)
    if not key:
        return None
    now = timezone.now()
    with transaction.atomic():
        throttle, _ = LoginThrottle.objects.select_for_update().get_or_create(identifier=key)
        # Les échecs anciens (au-delà de la durée de blocage) ne comptent plus.
        if throttle.last_failure_at and now - throttle.last_failure_at > _lock_delay():
            throttle.failures = 0
        throttle.failures += 1
        throttle.last_failure_at = now
        newly_locked = None
        if throttle.failures >= settings.MITRUN_LOGIN_MAX_FAILURES:
            throttle.locked_until = now + _lock_delay()
            throttle.failures = 0
            newly_locked = throttle.locked_until
        throttle.save()
    return newly_locked


def clear_failures(identifier: str) -> None:
    LoginThrottle.objects.filter(identifier=normalize_identifier(identifier)).delete()


def minutes_left(until) -> int:
    seconds = max(0, (until - timezone.now()).total_seconds())
    return max(1, int((seconds + 59) // 60))
