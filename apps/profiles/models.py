from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.core.images import dated_upload_path


def avatar_upload_to(instance, filename):
    return dated_upload_path("avatars")


def banner_upload_to(instance, filename):
    return dated_upload_path("bannieres")


class Profile(models.Model):
    """Profil public d'un membre (créé automatiquement à l'inscription)."""

    AVATAR_RATIO = 1.0
    AVATAR_WIDTH = 640
    BANNER_RATIO = 3.0
    BANNER_WIDTH = 1800

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="membre",
        on_delete=models.CASCADE,
        related_name="profile",
    )
    display_name = models.CharField("nom affiché", max_length=60, blank=True)
    avatar = models.ImageField("photo de profil", upload_to=avatar_upload_to, blank=True)
    banner = models.ImageField("bannière", upload_to=banner_upload_to, blank=True)
    bio = models.CharField("bio", max_length=300, blank=True)
    city = models.CharField("ville", max_length=80, blank=True)
    country = models.CharField("pays", max_length=60, blank=True, default="Cameroun")
    website = models.URLField("site web", max_length=200, blank=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "profil"
        verbose_name_plural = "profils"

    def __str__(self) -> str:
        return self.name

    @property
    def name(self) -> str:
        return self.display_name or self.user.username

    @property
    def location(self) -> str:
        return ", ".join(part for part in (self.city, self.country) if part)


class Follow(models.Model):
    """Abonnement d'un membre à un autre."""

    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="abonné",
        on_delete=models.CASCADE,
        related_name="following_links",
    )
    following = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="suivi",
        on_delete=models.CASCADE,
        related_name="follower_links",
    )
    created_at = models.DateTimeField("depuis le", auto_now_add=True)

    class Meta:
        verbose_name = "abonnement entre membres"
        verbose_name_plural = "abonnements entre membres"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["follower", "following"], name="follow_unique_pair"),
            models.CheckConstraint(condition=~Q(follower=F("following")), name="follow_not_self"),
        ]
        indexes = [models.Index(fields=["following", "created_at"])]

    def __str__(self) -> str:
        return f"{self.follower} → {self.following}"
