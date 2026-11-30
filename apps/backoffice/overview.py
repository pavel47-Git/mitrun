"""
Chiffres du back-office : vue d'ensemble, liste « À traiter », pilotage de la
plateforme (séries quotidiennes) et file de modération.
"""

from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from django.urls import reverse
from django.utils import timezone

from apps.core.models import AuditLog, ContactMessage
from apps.finance.models import LedgerEntry, VerificationRequest
from apps.payments.models import Payment
from apps.posts.models import Comment, Post, Story
from apps.professional_profiles.models import ProfessionalApplication
from apps.reports.models import Report

User = get_user_model()

PILOT_PERIODS = (30, 90)
ACTION_ICONS = {
    AuditLog.Action.LOGIN_FAILED: "alert",
    AuditLog.Action.LOCKOUT: "lock",
    AuditLog.Action.REGISTER: "user",
    AuditLog.Action.ROLE_SWITCH: "refresh",
    AuditLog.Action.PRO_DECISION: "bolt",
    AuditLog.Action.VERIFICATION_DECISION: "verified",
    AuditLog.Action.PAYMENT: "shield",
    AuditLog.Action.CREATE: "plus",
    AuditLog.Action.UPDATE: "edit",
    AuditLog.Action.DELETE: "trash",
}
QUIET_ACTIONS = (AuditLog.Action.LOGIN, AuditLog.Action.LOGOUT)


def _int(value) -> int:
    return int(value or 0)


def _since(days: int):
    return timezone.now() - timedelta(days=days)


def open_report_targets() -> int:
    return (
        Report.objects.filter(status=Report.Status.OPEN)
        .values("content_type_id", "object_id")
        .distinct()
        .count()
    )


def todo_counts() -> dict:
    return {
        "pro": ProfessionalApplication.objects.filter(status=ProfessionalApplication.Status.PENDING).count(),
        "badges": VerificationRequest.objects.filter(status=VerificationRequest.Status.PENDING).count(),
        "reports": open_report_targets(),
        "contact": ContactMessage.objects.filter(is_handled=False).count(),
    }


def todo_items(counts: dict | None = None) -> list[dict]:
    counts = counts or todo_counts()
    return [
        {
            "key": "pro", "label": "Demandes pro", "icon": "bolt", "count": counts["pro"],
            "text": "Activités à valider à la main", "url": reverse("pro:review_list"),
        },
        {
            "key": "badges", "label": "Badges Vérifié payés", "icon": "verified", "count": counts["badges"],
            "text": "Profils à contrôler avant le badge", "url": reverse("finance:certifications"),
        },
        {
            "key": "reports", "label": "Signalements", "icon": "flag", "count": counts["reports"],
            "text": "Contenus signalés en attente", "url": reverse("backoffice:moderation"),
        },
        {
            "key": "contact", "label": "Messages de contact", "icon": "mail", "count": counts["contact"],
            "text": "Questions reçues sans réponse",
            "url": f"{reverse('backoffice:list', args=['messages-contact'])}?is_handled=0",
        },
    ]


def overview() -> dict:
    month = _since(30)
    members = User.objects.count()
    new_members = User.objects.filter(date_joined__gte=month).count()
    succeeded = Payment.objects.filter(status=Payment.Status.SUCCEEDED)
    volume = succeeded.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    volume_month = succeeded.filter(paid_at__gte=month).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    ledger = LedgerEntry.objects.filter(refunded_at__isnull=True)
    commissions = ledger.aggregate(total=Sum("commission"))["total"] or Decimal("0")
    commissions_month = ledger.filter(created_at__gte=month).aggregate(total=Sum("commission"))["total"] or Decimal("0")
    posts = Post.objects.count()
    posts_month = Post.objects.filter(created_at__gte=month).count()
    return {
        "kpis": [
            {"key": "members", "label": "Membres", "value": members, "extra": f"+{new_members} sur 30 jours", "tone": "brand"},
            {"key": "volume", "label": "Volume des paiements", "value": _int(volume), "suffix": "XAF",
             "extra": f"{_int(volume_month):,} XAF sur 30 jours".replace(",", " "), "tone": "surface"},
            {"key": "commissions", "label": "Commissions", "value": _int(commissions), "suffix": "XAF",
             "extra": f"{_int(commissions_month):,} XAF sur 30 jours".replace(",", " "), "tone": "surface"},
            {"key": "posts", "label": "Publications", "value": posts, "extra": f"+{posts_month} sur 30 jours", "tone": "invert"},
        ],
        "pros": ProfessionalApplication.objects.filter(status=ProfessionalApplication.Status.APPROVED).count(),
        "payments_count": succeeded.count(),
    }


def recent_activity(limit: int = 12) -> list[dict]:
    entries = AuditLog.objects.exclude(action__in=QUIET_ACTIONS).select_related("actor")[:limit]
    return [
        {
            "icon": ACTION_ICONS.get(entry.action, "info"),
            "action": entry.get_action_display(),
            "actor": entry.actor.username if entry.actor_id else "",
            "target": entry.target_repr,
            "message": entry.message,
            "at": entry.created_at,
        }
        for entry in entries
    ]


# --- Pilotage ------------------------------------------------------------------------------------


def _days(days: int) -> list:
    today = timezone.localdate()
    return [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]


def _bucket(rows, days: list) -> list:
    totals = defaultdict(Decimal)
    for moment, value in rows:
        if moment is None:
            continue
        totals[timezone.localtime(moment).date()] += Decimal(value or 0)
    return [_int(totals.get(day, 0)) for day in days]


def pilot(days: int) -> dict:
    if days not in PILOT_PERIODS:
        days = PILOT_PERIODS[0]
    axis = _days(days)
    since = timezone.make_aware(datetime.combine(axis[0], time.min))
    payments = Payment.objects.filter(status=Payment.Status.SUCCEEDED, paid_at__gte=since)
    ledger = LedgerEntry.objects.filter(created_at__gte=since, refunded_at__isnull=True)

    series = {
        "days": [day.isoformat() for day in axis],
        "volume": _bucket(payments.values_list("paid_at", "amount"), axis),
        "commissions": _bucket(ledger.values_list("created_at", "commission"), axis),
        "members": _bucket(((moment, 1) for moment in User.objects.filter(date_joined__gte=since).values_list("date_joined", flat=True)), axis),
        "posts": _bucket(((moment, 1) for moment in Post.objects.filter(created_at__gte=since).values_list("created_at", flat=True)), axis),
    }

    purposes = []
    labels = dict(Payment.Purpose.choices)
    for row in payments.values("purpose").annotate(count=Count("id"), total=Sum("amount")).order_by("-total"):
        purposes.append({"label": labels.get(row["purpose"], row["purpose"]), "count": row["count"], "total": _int(row["total"])})
    biggest = max((item["total"] for item in purposes), default=0) or 1
    for item in purposes:
        item["share"] = round(item["total"] * 100 / biggest)

    top = (
        ledger.filter(kind=LedgerEntry.Kind.SALE, beneficiary__isnull=False)
        .values("beneficiary__username")
        .annotate(gross=Sum("gross"), net=Sum("net"), count=Count("id"))
        .order_by("-gross")[:5]
    )
    roles = dict(User.Role.choices)
    members_by_role = [
        {"label": roles.get(row["role"], row["role"]), "count": row["count"]}
        for row in User.objects.values("role").annotate(count=Count("id")).order_by("-count")
    ]
    return {
        "days": days,
        "series": series,
        "totals": {
            "volume": sum(series["volume"]),
            "commissions": sum(series["commissions"]),
            "members": sum(series["members"]),
            "posts": sum(series["posts"]),
        },
        "purposes": purposes,
        "top_pros": [
            {"username": row["beneficiary__username"], "gross": _int(row["gross"]), "net": _int(row["net"]), "count": row["count"]}
            for row in top
        ],
        "members_by_role": members_by_role,
    }


# --- Modération ----------------------------------------------------------------------------------


def moderation_queue(limit: int = 40) -> list[dict]:
    """Signalements ouverts regroupés par contenu, du plus signalé au moins signalé."""
    groups = (
        Report.objects.filter(status=Report.Status.OPEN)
        .values("content_type_id", "object_id")
        .annotate(count=Count("id"))
        .order_by("-count")[:limit]
    )
    queue = []
    for group in groups:
        reports = list(
            Report.objects.filter(
                status=Report.Status.OPEN, content_type_id=group["content_type_id"], object_id=group["object_id"]
            )
            .select_related("reporter", "content_type")
            .order_by("created_at")
        )
        first = reports[0]
        target = first.target
        queue.append(
            {
                "report": first,
                "count": group["count"],
                "reasons": sorted({report.get_reason_display() for report in reports}),
                "details": [report.details for report in reports if report.details][:3],
                "reporters": [report.reporter.username for report in reports if report.reporter_id][:5],
                "kind": first.content_type.model_class()._meta.verbose_name.capitalize() if first.content_type.model_class() else "Contenu",
                "url": target.get_absolute_url() if target is not None and hasattr(target, "get_absolute_url") else "",
                "missing": target is None,
            }
        )
    return queue


def hidden_content(limit: int = 12) -> list[dict]:
    """Derniers contenus masqués, pour pouvoir les rétablir."""
    items = []
    for section_key, model in (("publications", Post), ("commentaires", Comment), ("stories", Story)):
        for obj in model.objects.filter(is_hidden=True).select_related("author").order_by("-created_at")[:limit]:
            items.append(
                {
                    "section": section_key,
                    "kind": model._meta.verbose_name.capitalize(),
                    "obj": obj,
                    "text": (getattr(obj, "text", "") or "")[:140],
                    "author": obj.author.username if obj.author_id else "",
                    "at": obj.created_at,
                }
            )
    items.sort(key=lambda item: item["at"], reverse=True)
    return items[:limit]


def moderation_stats() -> dict:
    month = _since(30)
    handled = Report.objects.filter(handled_at__gte=month)
    return {
        "open": Report.objects.filter(status=Report.Status.OPEN).count(),
        "targets": open_report_targets(),
        "actioned": handled.filter(status=Report.Status.ACTIONED).count(),
        "dismissed": handled.filter(status=Report.Status.DISMISSED).count(),
        "hidden": Post.objects.filter(is_hidden=True).count()
        + Comment.objects.filter(is_hidden=True).count()
        + Story.objects.filter(is_hidden=True).count(),
        "reasons": [
            {"label": label, "count": count}
            for label, count in (
                (Report.Reason(row["reason"]).label, row["count"])
                for row in Report.objects.filter(created_at__gte=month)
                .values("reason")
                .annotate(count=Count("id"))
                .order_by("-count")
            )
        ],
    }
