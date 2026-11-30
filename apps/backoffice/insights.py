"""
Statistiques 360° du back-office : finances, membres, coachs, terrains, boutique,
communautés et événements, qualité et contenus du site.

Lecture seule : ces fonctions ne modifient rien et ne touchent à aucune règle
métier. Toutes les valeurs viennent de la base (paiements réussis, grand livre,
réservations, commandes…), sur une fenêtre glissante de 30 jours comparée aux
30 jours précédents.
"""

from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, F, Q, Sum
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.communities.models import Community, CommunityMembership
from apps.core.models import FeaturedItem, SiteAsset, SiteBanner
from apps.events.models import EventRegistration, SportEvent
from apps.facilities.models import Facility
from apps.finance.models import LedgerEntry
from apps.marketplace.models import Order, OrderItem, Product
from apps.messaging.models import Message
from apps.offers.models import Offer, OfferPurchase
from apps.payments.models import Payment
from apps.posts.models import Comment, Post, Story
from apps.professional_profiles.models import (
    CoachProfile,
    FacilityManagerProfile,
    OrganizerProfile,
    ProfessionalApplication,
    SellerProfile,
)
from apps.reports.models import Report

User = get_user_model()

WINDOW = 30
SPARK_DAYS = 14
SOLD_ORDERS = (Order.Status.PAID, Order.Status.SHIPPED, Order.Status.DELIVERED)
MOBILE_MONEY = (Payment.Method.MTN, Payment.Method.ORANGE)
# Couleur de chaque moyen de paiement dans les graphiques (vert lime, ambre, violet).
METHOD_TONES = {Payment.Method.MTN: "lime", Payment.Method.ORANGE: "amber", Payment.Method.CARD: "violet"}
METHOD_SHORT = {Payment.Method.MTN: "MTN", Payment.Method.ORANGE: "Orange", Payment.Method.CARD: "Carte"}


def _int(value) -> int:
    return int(value or 0)


def _delta(current, previous) -> int | None:
    """Évolution en % par rapport à la période précédente (None si rien avant)."""
    if not previous:
        return None
    return round((current - previous) * 100 / previous)


def _share(part, total) -> int:
    return round(part * 100 / total) if total else 0


def _windows():
    now = timezone.now()
    current = now - timedelta(days=WINDOW)
    previous = current - timedelta(days=WINDOW)
    return now, current, previous


def _axis(days: int) -> list:
    today = timezone.localdate()
    return [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]


def _series(rows, days: int) -> dict:
    """rows : (date/heure, valeur). Renvoie {"days": [...], "values": [...]} jour par jour."""
    axis = _axis(days)
    totals = defaultdict(Decimal)
    for moment, value in rows:
        if moment is not None:
            totals[timezone.localtime(moment).date()] += Decimal(value or 0)
    return {"days": [day.isoformat() for day in axis], "values": [_int(totals.get(day)) for day in axis]}


def _start(days: int):
    return timezone.make_aware(datetime.combine(_axis(days)[0], time.min))


# --- Finances ------------------------------------------------------------------------------------


def finances() -> dict:
    now, current, previous = _windows()
    paid = Payment.objects.filter(status=Payment.Status.SUCCEEDED)
    revenue = _int(paid.aggregate(v=Sum("amount"))["v"])
    revenue_now = _int(paid.filter(paid_at__gte=current).aggregate(v=Sum("amount"))["v"])
    revenue_before = _int(paid.filter(paid_at__gte=previous, paid_at__lt=current).aggregate(v=Sum("amount"))["v"])
    ledger = LedgerEntry.objects.filter(refunded_at__isnull=True)
    commissions = _int(ledger.aggregate(v=Sum("commission"))["v"])
    commissions_now = _int(ledger.filter(created_at__gte=current).aggregate(v=Sum("commission"))["v"])
    commissions_before = _int(ledger.filter(created_at__gte=previous, created_at__lt=current).aggregate(v=Sum("commission"))["v"])
    by_method = {row["method"]: row for row in paid.values("method").annotate(total=Sum("amount"), count=Count("id"))}
    methods = [
        {
            "key": key,
            "label": label,
            "total": _int(by_method.get(key, {}).get("total")),
            "count": by_method.get(key, {}).get("count", 0),
            "tone": METHOD_TONES[key],
            "short": METHOD_SHORT[key],
        }
        for key, label in Payment.Method.choices
    ]
    for method in methods:
        method["share"] = _share(method["total"], revenue)
    mobile_money = sum(m["total"] for m in methods if m["key"] in MOBILE_MONEY)
    refunded = _int(Payment.objects.filter(status=Payment.Status.REFUNDED).aggregate(v=Sum("amount"))["v"])
    start = _start(WINDOW)
    return {
        "revenue": revenue,
        "revenue_30": revenue_now,
        "revenue_delta": _delta(revenue_now, revenue_before),
        "commissions": commissions,
        "commissions_30": commissions_now,
        "commissions_delta": _delta(commissions_now, commissions_before),
        "take_rate": round(commissions * 100 / revenue, 1) if revenue else 0,
        "mobile_money": mobile_money,
        "mobile_money_share": _share(mobile_money, revenue),
        "methods": methods,
        "payments": sum(m["count"] for m in methods),
        "refunded": refunded,
        "series_revenue": _series(paid.filter(paid_at__gte=start).values_list("paid_at", "amount"), WINDOW),
        "series_commissions": _series(ledger.filter(created_at__gte=start).values_list("created_at", "commission"), WINDOW),
    }


# --- Membres -------------------------------------------------------------------------------------


def pro_user_ids() -> set:
    ids = set()
    for model in (CoachProfile, FacilityManagerProfile, SellerProfile, OrganizerProfile):
        ids.update(model.objects.filter(is_active=True).values_list("user_id", flat=True))
    return ids


def members() -> dict:
    now, current, previous = _windows()
    people = User.objects.filter(is_staff=False)
    total = people.count()
    pros = pro_user_ids()
    athletes = people.exclude(pk__in=pros).count()
    new_now = people.filter(date_joined__gte=current).count()
    new_before = people.filter(date_joined__gte=previous, date_joined__lt=current).count()
    active = people.filter(last_login__gte=current).count()
    return {
        "total": total,
        "athletes": athletes,
        "pros": len(pros),
        "new_30": new_now,
        "new_rate": _share(new_now, total),
        "new_delta": _delta(new_now, new_before),
        "active_30": active,
        "active_rate": _share(active, total),
        "series": _series(((d, 1) for d in people.filter(date_joined__gte=_start(SPARK_DAYS)).values_list("date_joined", flat=True)), SPARK_DAYS),
    }


# --- Coachs --------------------------------------------------------------------------------------


def coaches() -> dict:
    sold = OfferPurchase.objects.filter(
        offer__activity=Offer.Activity.COACH,
        status__in=(OfferPurchase.Status.ACTIVE, OfferPurchase.Status.EXHAUSTED, OfferPurchase.Status.EXPIRED),
    )
    sessions = sold.filter(sessions_total__isnull=False).aggregate(
        total=Sum("sessions_total"), left=Sum("sessions_remaining")
    )
    sessions_total = _int(sessions["total"])
    pending = ProfessionalApplication.objects.filter(status=ProfessionalApplication.Status.PENDING)
    return {
        "validated": CoachProfile.objects.filter(is_active=True).count(),
        "pending": pending.filter(activity="coach").count(),
        "pending_all": pending.count(),
        "sessions_booked": sessions_total,
        "sessions_done": sessions_total - _int(sessions["left"]),
        "monthly_active": sold.filter(status=OfferPurchase.Status.ACTIVE, sessions_total__isnull=True).count(),
        "offers": Offer.objects.filter(activity=Offer.Activity.COACH, is_active=True).count(),
    }


# --- Terrains ------------------------------------------------------------------------------------


def facilities() -> dict:
    now = timezone.now()
    online = Facility.objects.filter(status=Facility.Status.PUBLISHED)
    capacity_per_day = sum(max(0, f.closing_hour - f.opening_hour) for f in online.only("opening_hour", "closing_hour"))
    held = Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.COMPLETED) | Q(status=Booking.Status.PENDING, paid_at__isnull=False)
    upcoming = Booking.objects.filter(held, facility__in=online, start_at__gte=now, start_at__lt=now + timedelta(days=WINDOW))
    hours_next = _int(upcoming.aggregate(v=Sum("hours"))["v"])
    capacity = capacity_per_day * WINDOW
    hours_total = _int(Booking.objects.filter(held).aggregate(v=Sum("hours"))["v"])
    to_confirm = Booking.objects.filter(status=Booking.Status.PENDING, paid_at__isnull=False).count()
    return {
        "online": online.count(),
        "drafts": Facility.objects.filter(status=Facility.Status.DRAFT).count(),
        "hours_next": hours_next,
        "capacity_next": capacity,
        "occupancy": round(hours_next * 100 / capacity, 1) if capacity else 0,
        "hours_total": hours_total,
        "to_confirm": to_confirm,
        "series": _series(
            Booking.objects.filter(held, start_at__gte=_start(SPARK_DAYS), start_at__lt=now + timedelta(days=1)).values_list("start_at", "hours"),
            SPARK_DAYS,
        ),
    }


# --- Boutique ------------------------------------------------------------------------------------


def shop() -> dict:
    sold = Order.objects.filter(status__in=SOLD_ORDERS)
    agg = sold.aggregate(total=Sum("total"), count=Count("id"))
    total, count = _int(agg["total"]), agg["count"] or 0
    top = list(
        OrderItem.objects.filter(order__status__in=SOLD_ORDERS)
        .values("name")
        .annotate(sold=Sum("quantity"), revenue=Sum(F("unit_price") * F("quantity")))
        .order_by("-sold", "-revenue")[:5]
    )
    best = max((row["sold"] for row in top), default=0) or 1
    for row in top:
        row["share"] = round(row["sold"] * 100 / best)
        row["revenue"] = _int(row["revenue"])
    return {
        "sales": total,
        "orders": count,
        "basket": round(total / count) if count else 0,
        "to_ship": Order.objects.filter(status=Order.Status.PAID).count(),
        "products": Product.objects.filter(is_visible=True).count(),
        "out_of_stock": Product.objects.filter(is_visible=True, stock=0).count(),
        "top": top,
        "series": _series(sold.filter(paid_at__gte=_start(SPARK_DAYS)).values_list("paid_at", "total"), SPARK_DAYS),
    }


# --- Communautés et événements -------------------------------------------------------------------


def community() -> dict:
    now, current, _ = _windows()
    talking = (
        Message.objects.filter(conversation__kind="community", created_at__gte=current)
        .values("conversation__community")
        .distinct()
        .count()
    )
    registrations = EventRegistration.objects.filter(status=EventRegistration.Status.CONFIRMED)
    return {
        "groups": Community.objects.filter(is_active=True).count(),
        "groups_talking": talking,
        "members": CommunityMembership.objects.filter(status=CommunityMembership.Status.ACTIVE).count(),
        "messages": Message.objects.count(),
        "messages_30": Message.objects.filter(created_at__gte=current).count(),
        "registrations": registrations.count(),
        "registrations_30": registrations.filter(created_at__gte=current).count(),
        "events_upcoming": SportEvent.objects.filter(status=SportEvent.Status.PUBLISHED, starts_at__gte=now).count(),
        "series": _series(((d, 1) for d in Message.objects.filter(created_at__gte=_start(SPARK_DAYS)).values_list("created_at", flat=True)), SPARK_DAYS),
    }


# --- Qualité et contenus du site -----------------------------------------------------------------


def quality() -> dict:
    open_reports = Report.objects.filter(status=Report.Status.OPEN)
    banners = {banner.page: banner for banner in SiteBanner.objects.all()}
    pages = []
    for key, label in SiteBanner.Page.choices:
        banner = banners.get(key)
        pages.append(
            {
                "label": label,
                "banner": banner,
                "url": banner.image.url if banner and banner.image else "",
                "active": bool(banner and banner.is_active and banner.image),
                "edit": reverse("backoffice:edit", args=["bannieres", banner.pk]) if banner else reverse("backoffice:create", args=["bannieres"]),
            }
        )
    hero = SiteAsset.objects.filter(key=SiteAsset.Key.HOME_VISUAL).first()
    return {
        "reports_open": open_reports.count(),
        "reports_targets": open_reports.values("content_type_id", "object_id").distinct().count(),
        "hidden": Post.objects.filter(is_hidden=True).count()
        + Comment.objects.filter(is_hidden=True).count()
        + Story.objects.filter(is_hidden=True).count(),
        "pages": pages,
        "banners_active": sum(1 for page in pages if page["active"]),
        "hero_url": hero.file.url if hero and hero.file else static("img/photos/athlete.jpg"),
        "hero_custom": bool(hero and hero.file),
        "featured": FeaturedItem.objects.filter(is_active=True).count(),
    }


# --- Ensemble ------------------------------------------------------------------------------------


def snapshot() -> dict:
    data = {
        "finances": finances(),
        "members": members(),
        "coaches": coaches(),
        "facilities": facilities(),
        "shop": shop(),
        "community": community(),
        "quality": quality(),
        "updated_at": timezone.localtime().strftime("%H:%M:%S"),
    }
    data["charts"] = charts(data)
    return data


def compact(value: int) -> str:
    """12 500 -> « 13 k », 1 250 000 -> « 1,3 M » (chiffre géant au centre de l'anneau)."""
    if value >= 1_000_000:
        return f"{round(value / 1_000_000, 1)} M".replace(".", ",").replace(",0 M", " M")
    if value >= 1000:
        return f"{round(value / 1000)} k"
    return str(value)


def charts(data: dict) -> dict:
    """Données des graphiques de la page (lues par static/js/modules/charts.js)."""
    fin = data["finances"]
    return {
        "methods": {
            "type": "donut",
            "segments": [{"label": m["label"], "value": m["total"], "tone": m["tone"]} for m in fin["methods"]],
            "center": compact(fin["revenue"]),
            "caption": "XAF encaissés",
        },
        "revenue": {
            "type": "spline",
            "days": fin["series_revenue"]["days"],
            "unit": "XAF",
            "series": [
                {"label": "XAF encaissés", "values": fin["series_revenue"]["values"], "tone": "lime"},
                {"label": "XAF de commissions", "values": fin["series_commissions"]["values"], "tone": "violet"},
            ],
        },
        "members": {"type": "bars", "days": data["members"]["series"]["days"], "values": data["members"]["series"]["values"],
                    "tone": "lime", "unit": "inscription(s)", "axis": False},
        "facilities": {"type": "bars", "days": data["facilities"]["series"]["days"], "values": data["facilities"]["series"]["values"],
                       "tone": "amber", "unit": "heure(s) réservée(s)", "axis": False},
        "shop": {"type": "bars", "days": data["shop"]["series"]["days"], "values": data["shop"]["series"]["values"],
                 "tone": "lime", "unit": "XAF", "axis": False},
        "community": {"type": "spline", "days": data["community"]["series"]["days"], "axis": False,
                      "series": [{"label": "message(s)", "values": data["community"]["series"]["values"], "tone": "violet"}]},
    }


def live() -> dict:
    """Chiffres clés rafraîchis par la page (JSON léger)."""
    fin = finances()
    return {
        "updated_at": timezone.localtime().strftime("%H:%M:%S"),
        "values": {
            "revenue": fin["revenue"],
            "commissions": fin["commissions"],
            "mobile_money": fin["mobile_money"],
            "members": User.objects.filter(is_staff=False).count(),
            "reports": Report.objects.filter(status=Report.Status.OPEN).count(),
            "messages_30": Message.objects.filter(created_at__gte=timezone.now() - timedelta(days=WINDOW)).count(),
        },
    }
