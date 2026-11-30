"""Écriture dans le journal d'audit."""

import logging

from .models import AuditLog
from .security import client_ip

logger = logging.getLogger("mitrun.audit")


def audit(action, *, request=None, actor=None, target=None, message: str = "", **metadata) -> AuditLog:
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            actor = user
    entry = AuditLog(
        actor=actor,
        action=action,
        message=message[:255],
        metadata=metadata,
    )
    if target is not None:
        entry.target_type = f"{target._meta.app_label}.{target._meta.model_name}"
        entry.target_id = str(target.pk) if target.pk is not None else ""
        entry.target_repr = str(target)[:255]
    if request is not None:
        entry.ip_address = client_ip(request)
        entry.user_agent = request.headers.get("User-Agent", "")[:255]
    entry.save()
    logger.info("audit %s actor=%s target=%s", action, getattr(actor, "pk", None), entry.target_repr)
    return entry
