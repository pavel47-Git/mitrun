"""
Statistiques de l'espace pro (cahier des charges 11.2) : indicateurs des 30 derniers
jours comparés aux 30 précédents, séries quotidiennes pour les graphiques, calendrier
d'activité sur 12 semaines, revenus et démarrage offert.

Toutes les dates sont regroupées par jour dans le fuseau du site (Afrique/Douala).
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.finance.models import LedgerEntry, PlatformSettings, ProClick
from apps.professional_profiles.models import Activity
from apps.professional_profiles.services import validated_activities
from apps.profiles.models import Follow

WINDOW_DAYS = 30
CALENDAR_WEEKS = 12


@dataclass
class Source:
    """Une famille d'événements d'activité selon le métier (commandes, réservations…)."""

    key: str
    label: str
    queryset: object
    date_field: str


def activity_sources(user) -> list[Source]:
    activities = validated_activities(user)
    sources = []
    if Activity.SELLER in activities:
        from apps.marketplace.models import Order

        sources.append(Source("orders", "Commandes", Order.objects.filter(shop__owner=user, paid_at__isnull=False), "paid_at"))
    if Activity.FACILITY_MANAGER in activities:
        from apps.bookings.models import Booking

        sources.append(Source("bookings", "Réservations", Booking.objects.filter(facility__manager=user, paid_at__isnull=False), "paid_at"))
    if Activity.COACH in activities or Activity.FACILITY_MANAGER in activities:
        from apps.offers.models import OfferPurchase

        sources.append(
            Source("subscriptions", "Souscriptions", OfferPurchase.objects.filter(offer__owner=user, activated_at__isnull=False), "activated_at")
        )
    if Activity.ORGANIZER in activities:
        from apps.events.models import EventRegistration

        sources.append(
            Source("registrations", "Inscriptions", EventRegistration.objects.filter(event__organizer=user, confirmed_at__isnull=False), "confirmed_at")
        )
    return sources


def _windows(now=None):
    now = now or timezone.now()
    current = (now - timedelta(days=WINDOW_DAYS), now)
    previous = (now - timedelta(days=2 * WINDOW_DAYS), now - timedelta(days=WINDOW_DAYS))
    return current, previous


def _count(queryset, field: str, window) -> int:
    return queryset.filter(**{f"{field}__gte": window[0], f"{field}__lt": window[1]}).count()


def _ledger(user):
    return LedgerEntry.objects.filter(beneficiary=user, kind=LedgerEntry.Kind.SALE)


def _net(user, window) -> int:
    total = _ledger(user).filter(refunded_at__isnull=True, created_at__gte=window[0], created_at__lt=window[1]).aggregate(n=Sum("net"))["n"]
    return int(total or 0)


def delta_percent(current: float, previous: float) -> int | None:
    """Évolution en % ; None quand la période précédente est vide (pas de comparaison possible)."""
    if not previous:
        return None
    return round(100 * (current - previous) / previous)


def window_counts(user) -> dict:
    """Valeurs des 30 derniers jours et des 30 précédents, par indicateur (sert aussi à la santé de l'activité)."""
    from apps.posts.models import Post

    current, previous = _windows()
    rows = {
        "net": ("Revenu net", "XAF", _net(user, current), _net(user, previous)),
        "followers": ("Nouveaux abonnés", "", _count(Follow.objects.filter(following=user), "created_at", current),
                      _count(Follow.objects.filter(following=user), "created_at", previous)),
        "visits": ("Visites uniques", "", _count(ProClick.objects.filter(owner=user), "created_at", current),
                   _count(ProClick.objects.filter(owner=user), "created_at", previous)),
        "posts": ("Publications", "", _count(Post.objects.filter(author=user), "created_at", current),
                  _count(Post.objects.filter(author=user), "created_at", previous)),
    }
    for source in activity_sources(user):
        rows[source.key] = (source.label, "", _count(source.queryset, source.date_field, current), _count(source.queryset, source.date_field, previous))
    return rows


def kpis(user) -> list[dict]:
    from apps.reviews.services import pro_summary

    items = [
        {"key": key, "label": label, "suffix": suffix, "value": cur, "previous": prev, "delta": delta_percent(cur, prev)}
        for key, (label, suffix, cur, prev) in window_counts(user).items()
    ]
    rating = pro_summary(user)
    items.append(
        {
            "key": "rating",
            "label": f"Note · {rating['count']} avis",
            "suffix": "/5",
            "value": str(rating["average"]).replace(".", ",") if rating["count"] else "—",
            "previous": None,
            "delta": None,
        }
    )
    return items


def _per_day(queryset, field: str, start, value=None) -> dict:
    rows = queryset.filter(**{f"{field}__gte": start}).annotate(day=TruncDate(field)).values("day")
    rows = rows.annotate(v=Sum(value) if value else Count("pk")).values_list("day", "v")
    return {day: int(v or 0) for day, v in rows}


def daily_series(user, days: int = WINDOW_DAYS) -> dict:
    """Séries quotidiennes : revenu net, activité (tous métiers), visites, nouveaux abonnés."""
    today = timezone.localdate()
    first = today - timedelta(days=days - 1)
    start = timezone.make_aware(datetime.combine(first, time.min))
    net = _per_day(_ledger(user).filter(refunded_at__isnull=True), "created_at", start, "net")
    visits = _per_day(ProClick.objects.filter(owner=user), "created_at", start)
    followers = _per_day(Follow.objects.filter(following=user), "created_at", start)
    activity: dict[date, int] = {}
    for source in activity_sources(user):
        for day, value in _per_day(source.queryset, source.date_field, start).items():
            activity[day] = activity.get(day, 0) + value
    labels = [first + timedelta(days=offset) for offset in range(days)]
    return {
        "days": [day.isoformat() for day in labels],
        "net": [net.get(day, 0) for day in labels],
        "activity": [activity.get(day, 0) for day in labels],
        "visits": [visits.get(day, 0) for day in labels],
        "followers": [followers.get(day, 0) for day in labels],
    }


def activity_calendar(user) -> list[dict]:
    """Calendrier d'activité (12 semaines, du lundi au dimanche) : transactions + événements d'activité + publications."""
    from apps.posts.models import Post

    today = timezone.localdate()
    first = today - timedelta(days=today.weekday() + 7 * (CALENDAR_WEEKS - 1))
    start = timezone.make_aware(datetime.combine(first, time.min))
    totals: dict[date, int] = {}
    sources = [(_ledger(user), "created_at"), (Post.objects.filter(author=user), "created_at")]
    sources += [(source.queryset, source.date_field) for source in activity_sources(user)]
    for queryset, field in sources:
        for day, value in _per_day(queryset, field, start).items():
            totals[day] = totals.get(day, 0) + value
    peak = max(totals.values(), default=0)
    cells = []
    for offset in range((today - first).days + 1):
        day = first + timedelta(days=offset)
        count = totals.get(day, 0)
        level = 0 if not count else min(4, 1 + int(3 * count / peak)) if peak else 0
        cells.append({"date": day.isoformat(), "count": count, "level": level})
    return cells


def recent_transactions(user, limit: int = 6) -> list[dict]:
    entries = _ledger(user).select_related("payment", "payment__payer", "payment__receipt").order_by("-created_at")[:limit]
    return [
        {
            "date": timezone.localtime(entry.created_at).strftime("%d/%m %H:%M"),
            "label": entry.payment.description,
            "payer": entry.payment.payer.username,
            "net": int(entry.net),
            "refunded": entry.refunded_at is not None,
            "receipt": getattr(getattr(entry.payment, "receipt", None), "number", ""),
        }
        for entry in entries
    ]


def live_payload(user) -> dict:
    """Tout ce que la page « Statistiques » rafraîchit toutes les 10 s."""
    return {
        "updated_at": timezone.localtime().strftime("%H:%M:%S"),
        "kpis": kpis(user),
        "series": daily_series(user),
        "calendar": activity_calendar(user),
        "transactions": recent_transactions(user),
    }


# --- Revenus ------------------------------------------------------------------------------------


def revenue_summary(user) -> dict:
    now = timezone.localtime()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    valid = _ledger(user).filter(refunded_at__isnull=True)

    def totals(queryset):
        agg = queryset.aggregate(gross=Sum("gross"), commission=Sum("commission"), net=Sum("net"), count=Count("pk"))
        return {key: int(agg[key] or 0) for key in ("gross", "commission", "net", "count")}

    by_activity = []
    labels = dict(Activity.choices)
    for row in valid.values("activity").annotate(gross=Sum("gross"), net=Sum("net"), count=Count("pk")).order_by("-net"):
        by_activity.append({"label": labels.get(row["activity"], "Autre"), "gross": int(row["gross"] or 0), "net": int(row["net"] or 0), "count": row["count"]})
    refunded = _ledger(user).filter(refunded_at__isnull=False).aggregate(n=Sum("gross"))["n"] or Decimal(0)
    return {
        "all_time": totals(valid),
        "month": totals(valid.filter(created_at__gte=month_start)),
        "by_activity": by_activity,
        "refunded": int(refunded),
    }


def franchise_progress(user) -> list[dict]:
    """Barres de progression du démarrage offert, selon les métiers du pro."""
    from apps.finance.commission import prior_sales
    from apps.finance.visits import unique_visits

    platform = PlatformSettings.load()
    activities = validated_activities(user)
    bars = []
    if Activity.SELLER in activities:
        done = prior_sales(user)
        bars.append({"label": "Boutique : ventes sans commission", "done": min(done, platform.shop_free_sales), "total": platform.shop_free_sales})
    if Activity.COACH in activities:
        done = unique_visits(ProClick.Kind.COACH, user.pk)
        bars.append({"label": "Profil de coach : visites uniques", "done": min(done, platform.coach_free_visits), "total": platform.coach_free_visits})
    if Activity.FACILITY_MANAGER in activities:
        from apps.facilities.models import Facility

        for facility in Facility.objects.filter(manager=user).order_by("name"):
            done = unique_visits(ProClick.Kind.FACILITY, facility.pk)
            bars.append({"label": f"{facility.name} : visites uniques", "done": min(done, platform.facility_free_visits), "total": platform.facility_free_visits})
    for bar in bars:
        bar["percent"] = round(100 * bar["done"] / bar["total"]) if bar["total"] else 100
        bar["complete"] = bar["done"] >= bar["total"]
    return bars


def transactions(user):
    return _ledger(user).select_related("payment", "payment__payer", "payment__receipt").order_by("-created_at")
