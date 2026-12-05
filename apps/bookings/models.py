import secrets
from math import ceil

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.facilities.models import Facility
from apps.payments.models import Payment


class Booking(models.Model):
    """Réservation d'un espace sportif sur un créneau horaire."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        CONFIRMED = "confirmed", "Confirmée"
        REFUSED = "refused", "Refusée"
        CANCELLED = "cancelled", "Annulée"
        COMPLETED = "completed", "Terminée"

    class CancelledBy(models.TextChoices):
        CLIENT = "client", "Client"
        MANAGER = "manager", "Gestionnaire"
        SYSTEM = "system", "Automatique"

    facility = models.ForeignKey(Facility, verbose_name="espace", on_delete=models.PROTECT, related_name="bookings")
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="client", on_delete=models.PROTECT, related_name="bookings"
    )
    start_at = models.DateTimeField("début", db_index=True)
    end_at = models.DateTimeField("fin")
    hours = models.PositiveSmallIntegerField("durée (heures)", validators=[MinValueValidator(1), MaxValueValidator(12)])
    price = models.DecimalField("prix (XAF)", max_digits=12, decimal_places=0)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    payment = models.OneToOneField(
        Payment, verbose_name="paiement", null=True, blank=True, on_delete=models.PROTECT, related_name="booking"
    )
    paid_at = models.DateTimeField("payée le", null=True, blank=True)
    note = models.CharField("message au gestionnaire", max_length=300, blank=True)
    manager_message = models.CharField("message du gestionnaire", max_length=300, blank=True)
    cancelled_by = models.CharField("annulée par", max_length=10, choices=CancelledBy.choices, blank=True)
    cancelled_at = models.DateTimeField("annulée le", null=True, blank=True)
    confirmed_at = models.DateTimeField("confirmée le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)

    class Meta:
        verbose_name = "réservation"
        verbose_name_plural = "réservations"
        ordering = ["-start_at"]
        indexes = [models.Index(fields=["facility", "start_at", "status"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(end_at__gt=models.F("start_at")), name="booking_end_after_start"),
        ]

    def __str__(self) -> str:
        return f"{self.facility} · {timezone.localtime(self.start_at):%d/%m/%Y %H:%M} · {self.client}"

    @property
    def is_paid(self) -> bool:
        return self.paid_at is not None

    @property
    def is_open(self) -> bool:
        return self.status in (self.Status.PENDING, self.Status.CONFIRMED)

    @property
    def hours_before_start(self) -> float:
        return (self.start_at - timezone.now()).total_seconds() / 3600


def generate_collection_token() -> str:
    return secrets.token_urlsafe(24)


class TeamCollection(models.Model):
    """
    Cotisation d'équipe : le capitaine réserve un créneau et ses coéquipiers paient
    chacun leur part. Chaque part est un paiement ordinaire de MITRUN (objet
    « Cotisation d'équipe »), avec son écriture au grand livre et son reçu à QR code.
    La réservation est réglée quand la somme est atteinte ; sinon, à l'échéance,
    tout le monde est remboursé et le créneau est libéré.
    """

    class Status(models.TextChoices):
        OPEN = "open", "En cours"
        COMPLETED = "completed", "Complète"
        EXPIRED = "expired", "Expirée"
        CANCELLED = "cancelled", "Annulée"

    booking = models.OneToOneField(
        Booking, verbose_name="réservation", on_delete=models.PROTECT, related_name="collection"
    )
    captain = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="capitaine", on_delete=models.PROTECT, related_name="team_collections"
    )
    participants = models.PositiveSmallIntegerField(
        "nombre de participants", validators=[MinValueValidator(2), MaxValueValidator(30)]
    )
    token = models.CharField(
        "jeton d'invitation", max_length=40, unique=True, default=generate_collection_token, editable=False
    )
    deadline = models.DateTimeField("date limite de la collecte", db_index=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    completed_at = models.DateTimeField("complète le", null=True, blank=True)
    closed_at = models.DateTimeField("clôturée le", null=True, blank=True)

    class Meta:
        verbose_name = "cotisation d'équipe"
        verbose_name_plural = "cotisations d'équipe"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Cotisation · {self.booking}"

    @property
    def total(self):
        return self.booking.price

    @property
    def share(self) -> int:
        """Part de chacun, arrondie à l'unité supérieure (la dernière part complète au franc près)."""
        return int(ceil(self.total / self.participants))

    @property
    def is_open(self) -> bool:
        return self.status == self.Status.OPEN and self.deadline > timezone.now()

    def contributions(self):
        """Paiements des parts (tous statuts), du plus ancien au plus récent."""
        return Payment.objects.filter(
            purpose=Payment.Purpose.TEAM,
            content_type=ContentType.objects.get_for_model(TeamCollection),
            object_id=self.pk,
        ).order_by("created_at")

    def get_absolute_url(self) -> str:
        from django.urls import reverse

        return reverse("bookings:collection", args=[self.token])

