"""Visites uniques des profils de coach et des espaces (franchise de démarrage, RG12)."""

import hashlib

from django.conf import settings
from django.db import IntegrityError, transaction

from .models import ProClick


def visitor_key(request) -> str:
    """Identifie un visiteur : le membre connecté, sinon sa session (empreinte, jamais la clé brute)."""
    if request.user.is_authenticated:
        return f"u{request.user.pk}"
    if not request.session.session_key:
        request.session.save()
    digest = hashlib.sha256(f"{settings.SECRET_KEY}:{request.session.session_key}".encode()).hexdigest()
    return f"s{digest[:40]}"


def record_visit(request, kind: str, target_id: int, owner) -> bool:
    """Enregistre une visite. Renvoie True si c'est une nouvelle visite unique."""
    if request.user.is_authenticated and request.user.pk == owner.pk:
        return False  # Les visites du pro lui-même ne comptent pas.
    try:
        with transaction.atomic():
            ProClick.objects.create(kind=kind, target_id=target_id, owner=owner, visitor_key=visitor_key(request))
    except IntegrityError:
        return False
    return True


def unique_visits(kind: str, target_id) -> int:
    if target_id is None:
        return 0
    return ProClick.objects.filter(kind=kind, target_id=target_id).count()
