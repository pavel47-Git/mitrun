"""
Panneau « métier » de l'espace pro, selon le rôle actif (coach, gestionnaire
d'espace, vendeur, organisateur). Lecture seule : les chiffres viennent des
réservations, souscriptions, commandes et inscriptions existantes.
"""

from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.events.models import EventRegistration, SportEvent
from apps.facilities.models import Facility
from apps.marketplace.models import Order, Product
from apps.offers.models import Offer, OfferPurchase
from apps.professional_profiles.models import Activity
from apps.professional_profiles.services import validated_activities

SOLD = (Order.Status.PAID, Order.Status.SHIPPED, Order.Status.DELIVERED)
PLANNING_DAYS = 7


def active_activity(user) -> str | None:
    """Rôle pro affiché : le mode actif s'il est pro, sinon la première activité validée."""
    activities = validated_activities(user)
    if user.role in activities:
        return user.role
    return activities[0] if activities else None


def _int(value) -> int:
    return int(value or 0)


def coach(user) -> dict:
    purchases = OfferPurchase.objects.filter(offer__owner=user, offer__activity=Offer.Activity.COACH)
    active = purchases.filter(status=OfferPurchase.Status.ACTIVE).select_related("member", "member__profile", "offer")
    sessions = purchases.filter(
        status__in=(OfferPurchase.Status.ACTIVE, OfferPurchase.Status.EXHAUSTED, OfferPurchase.Status.EXPIRED),
        sessions_total__isnull=False,
    ).aggregate(total=Sum("sessions_total"), left=Sum("sessions_remaining"))
    left = _int(active.aggregate(v=Sum("sessions_remaining"))["v"])
    rows = [
        {
            "date": purchase.ends_at,
            "title": purchase.member.display_name,
            "meta": f"{purchase.title} · jusqu'au {timezone.localtime(purchase.ends_at):%d/%m}" if purchase.ends_at else purchase.title,
            "value": f"{purchase.sessions_remaining} séance{'s' if (purchase.sessions_remaining or 0) > 1 else ''}"
            if purchase.sessions_total else "Mensuel",
            "url": reverse("offers:mine"),
        }
        for purchase in active.order_by("ends_at")[:5]
    ]
    return {
        "kind": Activity.COACH,
        "label": "Coach",
        "title": "Mes athlètes suivis",
        "tone": "violet",
        "stats": [
            ("Athlètes actifs", active.count(), "is-violet"),
            ("Séances à donner", left, "is-lime"),
            ("Séances données", _int(sessions["total"]) - _int(sessions["left"]), ""),
            ("Offres en ligne", Offer.objects.filter(owner=user, activity=Offer.Activity.COACH, is_active=True).count(), ""),
        ],
        "rows": rows,
        "empty": "Aucun athlète suivi pour l'instant : publie un forfait de séances.",
        "cta": ("Mes offres et souscriptions", reverse("offers:mine")),
    }


def facility_manager(user) -> dict:
    now = timezone.now()
    facilities = Facility.objects.filter(manager=user)
    published = facilities.filter(status=Facility.Status.PUBLISHED)
    held = Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.PENDING, paid_at__isnull=False)
    planning = (
        Booking.objects.filter(held, facility__in=facilities, start_at__gte=now, start_at__lt=now + timedelta(days=PLANNING_DAYS))
        .select_related("facility", "client", "client__profile")
        .order_by("start_at")
    )
    month = Booking.objects.filter(held, facility__in=published, start_at__gte=now, start_at__lt=now + timedelta(days=30))
    hours_month = _int(month.aggregate(v=Sum("hours"))["v"])
    capacity = sum(max(0, f.closing_hour - f.opening_hour) for f in published) * 30
    rows = []
    for booking in planning[:6]:
        start = timezone.localtime(booking.start_at)
        end = timezone.localtime(booking.end_at)
        rows.append(
            {
                "date": booking.start_at,
                "title": booking.facility.name,
                "meta": f"{start:%H:%M}–{end:%H:%M} · @{booking.client.username}",
                "value": booking.get_status_display() if booking.status == Booking.Status.CONFIRMED else "À confirmer",
                "url": reverse("bookings:received"),
            }
        )
    return {
        "kind": Activity.FACILITY_MANAGER,
        "label": "Gestionnaire d'espace",
        "title": f"Planning des {PLANNING_DAYS} prochains jours",
        "tone": "amber",
        "stats": [
            ("Créneaux cette semaine", planning.count(), "is-amber"),
            ("À confirmer", Booking.objects.filter(facility__in=facilities, status=Booking.Status.PENDING, paid_at__isnull=False).count(), "is-lime"),
            ("Occupation (30 j)", f"{round(hours_month * 100 / capacity, 1) if capacity else 0} %".replace(".", ","), ""),
            ("Espaces en ligne", published.count(), ""),
        ],
        "rows": rows,
        "empty": "Aucune réservation dans les 7 prochains jours.",
        "cta": ("Réservations reçues", reverse("bookings:received")),
    }


def seller(user) -> dict:
    now = timezone.localtime()
    orders = Order.objects.filter(shop__owner=user)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    sold_month = orders.filter(status__in=SOLD, paid_at__gte=month_start).aggregate(total=Sum("total"), count=Count("id"))
    to_ship = orders.filter(status=Order.Status.PAID).select_related("buyer").order_by("paid_at")
    products = Product.objects.filter(shop__owner=user)
    rows = [
        {
            "date": order.paid_at or order.created_at,
            "title": order.reference,
            "meta": f"@{order.buyer.username} · {order.city}",
            "value": f"{order.total:,} XAF".replace(",", " "),
            "url": order.get_absolute_url(),
        }
        for order in to_ship[:5]
    ]
    count = sold_month["count"] or 0
    return {
        "kind": Activity.SELLER,
        "label": "Vendeur",
        "title": "Commandes à expédier",
        "tone": "lime",
        "stats": [
            ("Ventes du mois", f"{_int(sold_month['total']):,} XAF".replace(",", " "), "is-lime"),
            ("Panier moyen", f"{round(_int(sold_month['total']) / count) if count else 0:,} XAF".replace(",", " "), ""),
            ("À expédier", to_ship.count(), "is-amber"),
            ("Ruptures", products.filter(is_visible=True, stock=0).count(), ""),
        ],
        "rows": rows,
        "empty": "Aucune commande en attente d'expédition.",
        "cta": ("Commandes reçues", reverse("marketplace:orders_received")),
    }


def organizer(user) -> dict:
    now = timezone.now()
    events = (
        SportEvent.objects.filter(organizer=user, status=SportEvent.Status.PUBLISHED, starts_at__gte=now)
        .annotate(confirmed=Count("registrations", filter=Q(registrations__status=EventRegistration.Status.CONFIRMED)))
        .order_by("starts_at")
    )
    rows = [
        {
            "date": event.starts_at,
            "title": event.title,
            "meta": f"{event.venue} · {event.confirmed}/{event.capacity} inscrits",
            "value": f"{round(event.confirmed * 100 / event.capacity) if event.capacity else 0} %",
            "url": event.get_absolute_url(),
        }
        for event in events[:5]
    ]
    registrations = EventRegistration.objects.filter(event__organizer=user, status=EventRegistration.Status.CONFIRMED)
    return {
        "kind": Activity.ORGANIZER,
        "label": "Organisateur",
        "title": "Mes prochains événements",
        "tone": "violet",
        "stats": [
            ("Événements à venir", events.count(), "is-violet"),
            ("Inscrits confirmés", registrations.count(), "is-lime"),
            ("Brouillons", SportEvent.objects.filter(organizer=user, status=SportEvent.Status.DRAFT).count(), ""),
        ],
        "rows": rows,
        "empty": "Aucun événement publié à venir.",
        "cta": ("Mes événements", reverse("events:organized")),
    }


BUILDERS = {
    Activity.COACH: coach,
    Activity.FACILITY_MANAGER: facility_manager,
    Activity.SELLER: seller,
    Activity.ORGANIZER: organizer,
}


def role_panel(user) -> dict | None:
    activity = active_activity(user)
    builder = BUILDERS.get(activity)
    return builder(user) if builder else None
