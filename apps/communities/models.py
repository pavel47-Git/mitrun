from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from apps.core.constants import SPORTS
from apps.core.images import dated_upload_path


def community_photo_upload_to(instance, filename):
    return dated_upload_path("communautes")


def community_banner_upload_to(instance, filename):
    return dated_upload_path("communautes/bannieres")


class Community(models.Model):
    """Communauté (cahier des charges 8.1) : groupe de sport avec son chat."""

    PHOTO_WIDTH = 640
    BANNER_WIDTH = 1800

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Publique"
        PRIVATE = "private", "Privée"

    name = models.CharField("nom", max_length=80)
    slug = models.SlugField("adresse", max_length=100, unique=True)
    description = models.TextField("description", max_length=2000)
    sport = models.CharField("sport", max_length=30, choices=SPORTS)
    visibility = models.CharField(
        "visibilité", max_length=10, choices=Visibility.choices, default=Visibility.PUBLIC,
        help_text="Publique : tout le monde rejoint en un clic. Privée : les demandes sont validées par l'équipe de la communauté.",
    )
    photo = models.ImageField("photo", upload_to=community_photo_upload_to)
    banner = models.ImageField("bannière", upload_to=community_banner_upload_to, blank=True)
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="créée par", on_delete=models.PROTECT, related_name="communities_created")
    is_active = models.BooleanField("active", default=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "communauté"
        verbose_name_plural = "communautés"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:90] or "communaute"
            slug, n = base, 2
            while Community.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("communities:detail", args=[self.slug])

    @property
    def is_private(self) -> bool:
        return self.visibility == self.Visibility.PRIVATE


class CommunityMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Créateur"
        ADMIN = "admin", "Modérateur"
        MEMBER = "member", "Membre"

    class Status(models.TextChoices):
        ACTIVE = "active", "Membre"
        PENDING = "pending", "Demande en attente"

    community = models.ForeignKey(Community, verbose_name="communauté", on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="community_memberships")
    role = models.CharField("rôle", max_length=10, choices=Role.choices, default=Role.MEMBER)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    created_at = models.DateTimeField("depuis le", auto_now_add=True)

    class Meta:
        verbose_name = "adhésion"
        verbose_name_plural = "adhésions"
        ordering = ["created_at"]
        constraints = [models.UniqueConstraint(fields=["community", "user"], name="one_membership_per_community")]

    def __str__(self) -> str:
        return f"{self.user} · {self.community} · {self.get_role_display()}"

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.ACTIVE

    @property
    def can_manage(self) -> bool:
        return self.is_active and self.role in (self.Role.OWNER, self.Role.ADMIN)
