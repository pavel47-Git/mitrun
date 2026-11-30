"""
Limitation du nombre de requêtes (connexion, inscription, contact, recherche,
chat, stories, paiements). Fenêtre fixe stockée dans le cache Django.
Les limites se règlent dans ``settings.MITRUN_RATE_LIMITS``.
"""

from functools import wraps

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render

from .http import json_error, wants_json
from .security import client_ip


def get_limit(scope: str) -> tuple[int, int]:
    try:
        return settings.MITRUN_RATE_LIMITS[scope]
    except KeyError as exc:
        raise KeyError(f"Aucune limite définie pour « {scope} » dans MITRUN_RATE_LIMITS.") from exc


def identity_for(request, by: str = "ip") -> str:
    if by == "user" and request.user.is_authenticated:
        return f"u{request.user.pk}"
    return f"ip{client_ip(request) or 'inconnue'}"


def hit(scope: str, identity: str, limit: int | None = None, period: int | None = None) -> bool:
    """Enregistre une requête. Renvoie True si elle est autorisée."""
    default_limit, default_period = get_limit(scope)
    limit = default_limit if limit is None else limit
    period = default_period if period is None else period
    key = f"mitrun:rl:{scope}:{identity}"
    if cache.add(key, 1, timeout=period):
        return limit >= 1
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=period)
        return limit >= 1
    return count <= limit


def reset(scope: str, identity: str) -> None:
    cache.delete(f"mitrun:rl:{scope}:{identity}")


def too_many_requests(request, scope: str):
    _, period = get_limit(scope)
    message = "Trop de tentatives en peu de temps. Patientez un instant puis réessayez."
    if wants_json(request):
        response = json_error(message, status=429)
    else:
        response = render(request, "429.html", {"retry_after": period}, status=429)
    response["Retry-After"] = str(period)
    return response


def rate_limit(scope: str, by: str = "ip", methods: tuple[str, ...] = ("POST",)):
    """
    Décorateur de vue. ``by`` vaut « ip » ou « user » (repli sur l'IP pour un
    visiteur). Seules les méthodes listées dans ``methods`` sont comptées.
    """

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if request.method in methods:
                if not hit(scope, identity_for(request, by)):
                    return too_many_requests(request, scope)
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
