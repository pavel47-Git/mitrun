from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.core.images import dated_upload_path
from apps.facilities.models import Facility
from apps.payments.models import Payment


def offer_photo_upload_to(instance, filename):
    return dated_upload_path("offres")


class Offer(models.Model):
    """
    Offre d'un pro (cahier des charges 6.4) :
    - forfait de séances (coach) : nombre de séances, durée de validité ;
    - abonnement mensuel (coach ou espace) : accès pendant 30 jours (durée réglable) ;
    - package / cours (espace) : nombre de séances, avec ou sans coach.
    """

    PHOTO_RATIO = 1.6
    PHOTO_WIDTH = 1400
    MIN_PRICE = 100

    class Kind(models.TextChoices):
        SESSION_PACK = "session_pack", "Forfait de séances"
        MONTHLY = "monthly", "Abonnement mensuel"
        PACKAGE = "package", "Package / cours"

    class Activity(models.TextChoices):
        COACH = "coach", "Coach"
        FACILITY_MANAGER = "facility_manager", "Espace sportif"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="pro", on_delete=models.CASCADE, related_name="offers")
    activity = models.CharField("proposée en tant que", max_length=20, choices=Activity.choices)
    kind = models.CharField("type d'offre", max_length=20, choices=Kind.choices)
    facility = models.ForeignKey(
        Facility, verbose_name="espace concerné", null=True, blank=True, on_delete=models.CASCADE, related_name="offers"
    )
    title = models.CharField("titre", max_length=120)
    description = models.TextField("description", max_length=2000)
    price = models.PositiveIntegerField("prix (XAF)", validators=[MinValueValidator(MIN_PRICE)])
    sessions = models.PositiveSmallIntegerField(
        "nombre de séances", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(500)]
    )
    validity_days = models.PositiveSmallIntegerField(
        "durée de validité (jours)", default=30, validators=[MinValueValidator(1), MaxValueValidator(366)]
    )
    with_coach = models.BooleanField("avec coach", default=False)
    photo = models.ImageField("photo", upload_to=offer_photo_upload_to, blank=True)
    is_active = models.BooleanField("proposée", default=True, db_index=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "offre"
        verbose_name_plural = "offres"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("offers:detail", args=[self.pk])

    @property
    def summary(self) -> str:
        if self.kind == self.Kind.MONTHLY:
            return f"Accès illimité pendant {self.validity_days} jours"
        coach = " avec coach" if self.kind == self.Kind.PACKAGE and self.with_coach else ""
        return f"{self.sessions} séance{'s' if (self.sessions or 0) > 1 else ''}{coach} · valable {self.validity_days} jours"


class OfferPurchase(models.Model):
    """Souscription d'un membre à une offre, activée automatiquement au paiement."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente de paiement"
        ACTIVE = "active", "Active"
        EXHAUSTED = "exhausted", "Séances épuisées"
        EXPIRED = "expired", "Expirée"
        CANCELLED = "cancelled", "Annulée"
        REFUNDED = "refunded", "Remboursée"

    offer = models.ForeignKey(Offer, verbose_name="offre", on_delete=models.PROTECT, related_name="purchases")
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.PROTECT, related_name="offer_purchases"
    )
    payment = models.OneToOneField(
        Payment, verbose_name="paiement", null=True, blank=True, on_delete=models.PROTECT, related_name="offer_purchase"
    )
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    title = models.CharField("offre (au moment de l'achat)", max_length=120)
    price = models.DecimalField("prix payé (XAF)", max_digits=12, decimal_places=0)
    sessions_total = models.PositiveSmallIntegerField("séances achetées", null=True, blank=True)
    sessions_remaining = models.PositiveSmallIntegerField("séances restantes", null=True, blank=True)
    starts_at = models.DateTimeField("début", null=True, blank=True)
    ends_at = models.DateTimeField("fin", null=True, blank=True)
    activated_at = models.DateTimeField("activée le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)

    class Meta:
        verbose_name = "souscription"
        verbose_name_plural = "souscriptions"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.member} · {self.title} · {self.get_status_display()}"

    @property
    def is_running(self) -> bool:
        return self.status == self.Status.ACTIVE and self.ends_at is not None and self.ends_at > timezone.now()

    @property
    def days_left(self) -> int:
        if not self.ends_at:
            return 0
        return max(0, (self.ends_at - timezone.now()).days)
