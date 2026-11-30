"""Fonctions de sécurité : adresse IP du client et redirections sûres."""

import ipaddress

from django.conf import settings
from django.utils.http import url_has_allowed_host_and_scheme


def client_ip(request) -> str | None:
    """
    Adresse IP du client. X-Forwarded-For n'est lu que si le site est
    explicitement déclaré derrière un proxy de confiance.
    """
    candidates = []
    if getattr(settings, "MITRUN_TRUST_X_FORWARDED_FOR", False):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            candidates.append(forwarded.split(",")[0].strip())
    candidates.append(request.META.get("REMOTE_ADDR", ""))
    for candidate in candidates:
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            continue
    return None


def is_safe_url(request, url: str | None) -> bool:
    if not url:
        return False
    return url_has_allowed_host_and_scheme(
        url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    )


def safe_next_url(request, url: str | None, fallback: str = "/") -> str:
    """Renvoie ``url`` s'il pointe vers le site lui-même, sinon ``fallback``."""
    return url if is_safe_url(request, url) else fallback


def next_url_from_request(request, fallback: str = "/") -> str:
    candidate = request.POST.get("next") or request.GET.get("next")
    return safe_next_url(request, candidate, fallback)
