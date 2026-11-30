"""Avis et notes : moyenne, répartition, dépôt d'un avis (un par membre et par objet)."""

from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Avg, Count
from django.urls import reverse

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment

from .models import Review


class ReviewError(Exception):
    pass


def _visible(queryset):
    return queryset.filter(is_hidden=False)


def summary(target_type: str, target_id: int) -> dict:
    reviews = _visible(Review.objects.filter(target_type=target_type, target_id=target_id))
    return _summarize(reviews)


def pro_summary(pro) -> dict:
    return _summarize(_visible(Review.objects.filter(pro=pro)))


def _summarize(reviews) -> dict:
    aggregate = reviews.aggregate(average=Avg("rating"), count=Count("id"))
    average = aggregate["average"]
    counts = dict(reviews.values_list("rating").annotate(n=Count("id")).values_list("rating", "n"))
    total = aggregate["count"]
    distribution = [
        {"stars": stars, "count": counts.get(stars, 0), "percent": round(100 * counts.get(stars, 0) / total) if total else 0}
        for stars in (5, 4, 3, 2, 1)
    ]
    return {
        "average": Decimal(str(average)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) if average is not None else None,
        "count": total,
        "distribution": distribution,
    }


def is_verified_client(author, pro) -> bool:
    """Le membre a déjà payé ce pro (réservation, offre, achat…)."""
    return Payment.objects.filter(payer=author, beneficiary=pro, status=Payment.Status.SUCCEEDED).exists()


def save_review(*, author, pro, target_type: str, target_id: int, rating: int, comment: str, url: str = "") -> tuple[Review, bool]:
    if author.pk == pro.pk:
        raise ReviewError("Vous ne pouvez pas noter votre propre activité.")
    review, created = Review.objects.update_or_create(
        author=author,
        target_type=target_type,
        target_id=target_id,
        defaults={
            "pro": pro,
            "rating": rating,
            "comment": comment.strip(),
            "is_verified_client": is_verified_client(author, pro),
        },
    )
    if created:
        notify(
            pro,
            Notification.Kind.REVIEW_RECEIVED,
            f"Nouvel avis : {rating}/5 de @{author.username}",
            comment.strip()[:300],
            url=url or reverse("reviews:mine"),
        )
    return review, created


def recent(target_type: str, target_id: int, limit: int = 10):
    return (
        _visible(Review.objects.filter(target_type=target_type, target_id=target_id))
        .select_related("author", "author__profile")[:limit]
    )
