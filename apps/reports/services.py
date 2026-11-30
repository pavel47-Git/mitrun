"""
Signalements (cahier des charges 5.4 et 12) : un membre signale une publication,
un commentaire, une story ou un membre ; l'équipe est prévenue, puis masque le
contenu ou classe le signalement sans suite. Chaque décision est historisée.
"""

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.notifications.services import notify_staff

from .models import Report, ReportModerationHistory


class ReportError(Exception):
    pass


def target_author(target):
    User = get_user_model()
    if isinstance(target, User):
        return target
    return getattr(target, "author", None)


def target_label(target) -> str:
    User = get_user_model()
    if isinstance(target, User):
        return f"Membre @{target.username}"
    name = target._meta.verbose_name.capitalize()
    text = getattr(target, "text", "") or ""
    author = target_author(target)
    who = f" de @{author.username}" if author else ""
    return f"{name}{who} : {text[:120]}" if text else f"{name}{who} (n° {target.pk})"


def file_report(*, reporter, target, reason: str, details: str = "") -> Report:
    if reason not in Report.Reason.values:
        raise ReportError("Choisis un motif.")
    author = target_author(target)
    if author is not None and author.pk == reporter.pk:
        raise ReportError("Tu ne peux pas signaler ton propre contenu.")
    content_type = ContentType.objects.get_for_model(target)
    if Report.objects.filter(
        reporter=reporter, content_type=content_type, object_id=target.pk, status=Report.Status.OPEN
    ).exists():
        raise ReportError("Tu as déjà signalé ce contenu : l'équipe va l'examiner.")
    try:
        with transaction.atomic():
            report = Report.objects.create(
                reporter=reporter,
                content_type=content_type,
                object_id=target.pk,
                target_label=target_label(target)[:200],
                reason=reason,
                details=details.strip(),
            )
    except IntegrityError as error:
        raise ReportError("Tu as déjà signalé ce contenu : l'équipe va l'examiner.") from error
    notify_staff(
        Notification.Kind.REPORT_NEW,
        f"Nouveau signalement : {report.get_reason_display()}",
        report.target_label,
        url=reverse("backoffice:moderation"),
    )
    return report


@transaction.atomic
def moderate(report: Report, actor, action: str, note: str = "") -> Report:
    """Masque le contenu (actioned) ou classe sans suite (dismissed), pour tous les signalements ouverts du même objet."""
    if action not in (Report.Status.ACTIONED, Report.Status.DISMISSED):
        raise ReportError("Décision inconnue.")
    target = report.target
    if action == Report.Status.ACTIONED and target is not None and hasattr(target, "is_hidden"):
        type(target).objects.filter(pk=target.pk).update(is_hidden=True)
    related = Report.objects.select_for_update().filter(
        content_type=report.content_type, object_id=report.object_id, status=Report.Status.OPEN
    )
    now = timezone.now()
    for item in related:
        item.status = action
        item.handled_by = actor
        item.handled_at = now
        item.save(update_fields=["status", "handled_by", "handled_at"])
        ReportModerationHistory.objects.create(report=item, actor=actor, action=action, note=note[:255])
    audit(AuditLog.Action.UPDATE, actor=actor, target=report, message=f"Signalement : {Report.Status(action).label}")
    report.refresh_from_db()
    return report
