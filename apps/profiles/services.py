"""Logique métier des profils : abonnements et compteurs."""

from django.db import IntegrityError, transaction

from .models import Follow


class FollowError(Exception):
    pass


def is_following(follower, target) -> bool:
    if not follower.is_authenticated or follower.pk == target.pk:
        return False
    return Follow.objects.filter(follower=follower, following=target).exists()


def toggle_follow(follower, target) -> bool:
    """Abonne ou désabonne. Renvoie True si le membre suit désormais la cible."""
    if follower.pk == target.pk:
        raise FollowError("Vous ne pouvez pas vous abonner à vous-même.")
    deleted, _ = Follow.objects.filter(follower=follower, following=target).delete()
    if deleted:
        return False
    try:
        with transaction.atomic():
            Follow.objects.create(follower=follower, following=target)
    except IntegrityError:
        # Double clic : l'abonnement existe déjà.
        pass
    return True


def follower_count(user) -> int:
    return Follow.objects.filter(following=user).count()


def following_count(user) -> int:
    return Follow.objects.filter(follower=user).count()


def profile_stats(user) -> list[dict]:
    """
    Compteurs affichés sur le profil public. Les phases suivantes ajoutent
    les publications et la note moyenne.
    """
    from apps.reviews.services import pro_summary

    from apps.posts.services import visible_posts

    stats = [
        {"key": "posts", "label": "Publications", "value": visible_posts().filter(author=user).count()},
        {"key": "followers", "label": "Abonnés", "value": follower_count(user)},
        {"key": "following", "label": "Abonnements", "value": following_count(user)},
    ]
    rating = pro_summary(user)
    if rating["count"]:
        stats.append({"key": "rating", "label": f"Note · {rating['count']} avis", "value": f"{str(rating['average']).replace('.', ',')}/5"})
    return stats


def decorate_coaches(queryset):
    """Ajoute is_boosted et is_verified aux profils de coach (cartes, tri de l'annuaire et de la recherche)."""
    from django.db.models import Exists, OuterRef
    from django.utils import timezone

    from apps.finance.models import BoostSubscription, VerificationRequest

    now = timezone.now()
    return queryset.annotate(
        is_boosted=Exists(
            BoostSubscription.objects.filter(user=OuterRef("user"), is_cancelled=False, starts_at__lte=now, ends_at__gt=now)
        ),
        is_verified=Exists(
            VerificationRequest.objects.filter(
                user=OuterRef("user"), status=VerificationRequest.Status.APPROVED, starts_at__lte=now, ends_at__gt=now
            )
        ),
    )
