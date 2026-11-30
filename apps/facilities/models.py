from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse

from apps.core.images import dated_upload_path


def cover_upload_to(instance, filename):
    return dated_upload_path("espaces")


class Facility(models.Model):
    """Espace sportif proposé à la réservation par un gestionnaire validé."""

    COVER_RATIO = 1.6  # 16:10
    COVER_WIDTH = 1600

    class Kind(models.TextChoices):
        FOOTBALL = "football", "Terrain de football"
        FIVE = "five", "Terrain de foot à 5"
        BASKETBALL = "basketball", "Terrain de basket"
        TENNIS = "tennis", "Court de tennis"
        PADEL = "padel", "Court de padel"
        GYM = "gym", "Salle de sport"
        STUDIO = "studio", "Salle de danse ou de yoga"
        POOL = "pool", "Piscine"
        MULTISPORT = "multisport", "Terrain multisport"
        TRACK = "track", "Piste d'athlétisme"
        OTHER = "other", "Autre espace"

    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        PUBLISHED = "published", "Publié"

    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="gestionnaire", on_delete=models.CASCADE, related_name="facilities"
    )
    name = models.CharField("nom", max_length=120)
    kind = models.CharField("type", max_length=20, choices=Kind.choices)
    description = models.TextField("description", max_length=3000)
    address = models.CharField("adresse", max_length=200)
    city = models.CharField("ville", max_length=80)
    capacity = models.PositiveIntegerField("capacité (personnes)", validators=[MinValueValidator(1), MaxValueValidator(100000)])
    equipment = models.TextField("équipements", blank=True, help_text="Un équipement par ligne.")
    phone = models.CharField("téléphone", max_length=20, blank=True)
    hourly_price = models.PositiveIntegerField("prix à l'heure (XAF)", validators=[MinValueValidator(100)])
    opening_hour = models.PositiveSmallIntegerField("ouverture", default=7, validators=[MaxValueValidator(23)])
    closing_hour = models.PositiveSmallIntegerField("fermeture", default=22, validators=[MinValueValidator(1), MaxValueValidator(24)])
    cover = models.ImageField("photo de couverture", upload_to=cover_upload_to, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "espace sportif"
        verbose_name_plural = "espaces sportifs"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(closing_hour__gt=models.F("opening_hour")), name="facility_hours_order"),
        ]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("facilities:detail", args=[self.pk])

    @property
    def is_published(self) -> bool:
        return self.status == self.Status.PUBLISHED

    @property
    def equipment_list(self) -> list[str]:
        return [line.strip() for line in self.equipment.splitlines() if line.strip()]

    @property
    def hours_label(self) -> str:
        return f"{self.opening_hour:02d} h – {self.closing_hour:02d} h"
