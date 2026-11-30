from django.conf import settings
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
