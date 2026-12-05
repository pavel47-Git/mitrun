"""
Données de l'espace athlète : suivi des commandes boutique, communautés et
forfaits en cours. Lecture seule (aucune règle métier ici).
"""

from django.db.models import Count, Q
from django.utils import timezone

from apps.core.assets import mono_class

# Étape d'une commande dans le suivi en 4 temps : payée, préparée, expédiée, livrée.
ORDER_STEPS = {"pending": 0, "paid": 1, "shipped": 3, "delivered": 4}


def orders(user, limit: int = 4) -> list[dict]:
    try:
        from apps.marketplace.models import Order
    except ImportError:
        return []
    items = Order.objects.filter(buyer=user).select_related("shop").order_by("-created_at")[:limit]
    return [
        {
            "reference": order.reference,
            "shop": order.shop.name,
            "total": order.total,
            "status": order.get_status_display(),
            "status_key": order.status,
            "step": ORDER_STEPS.get(order.status, 0),
            "closed": order.status in (Order.Status.CANCELLED, Order.Status.REFUNDED),
            "date": order.created_at,
            "url": order.get_absolute_url(),
        }
        for order in items
    ]


def communities(user, limit: int = 4) -> list[dict]:
    try:
        from apps.communities.models import Community, CommunityMembership
    except ImportError:
        return []
    memberships = (
        CommunityMembership.objects.filter(user=user, status=CommunityMembership.Status.ACTIVE, community__is_active=True)
        .select_related("community")
        .order_by("-created_at")[:limit]
    )
    ids = [m.community_id for m in memberships]
    sizes = dict(
        Community.objects.filter(pk__in=ids)
        .annotate(n=Count("memberships", filter=Q(memberships__status=CommunityMembership.Status.ACTIVE)))
        .values_list("pk", "n")
    )
    return [
        {
            "name": m.community.name,
            "sport": m.community.get_sport_display(),
            "role": m.get_role_display(),
            "members": sizes.get(m.community_id, 0),
            "photo": m.community.photo.url if m.community.photo else "",
            "photo_mono": bool(m.community.photo) and mono_class(m.community.photo) != "",
            "url": m.community.get_absolute_url(),
        }
        for m in memberships
    ]


def subscriptions(user, limit: int = 3) -> list[dict]:
    try:
        from apps.offers.models import OfferPurchase
    except ImportError:
        return []
    active = (
        OfferPurchase.objects.filter(member=user, status=OfferPurchase.Status.ACTIVE, ends_at__gt=timezone.now())
        .select_related("offer", "offer__owner")
        .order_by("ends_at")[:limit]
    )
    rows = []
    for purchase in active:
        total = purchase.sessions_total or 0
        left = purchase.sessions_remaining or 0
        rows.append(
            {
                "title": purchase.title,
                "pro": purchase.offer.owner.display_name,
                "left": left,
                "total": total,
                "used_percent": round((total - left) * 100 / total) if total else 0,
                "ends_at": purchase.ends_at,
                "url": purchase.offer.get_absolute_url(),
            }
        )
    return rows


def overview(user) -> dict:
    return {"athlete_orders": orders(user), "athlete_communities": communities(user), "athlete_subscriptions": subscriptions(user)}
