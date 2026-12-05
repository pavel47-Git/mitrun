import secrets

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MinValueValidator
from django.db import models

REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_payment_reference() -> str:
    return "PAY-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(10))


class Payment(models.Model):
    """
    Paiement générique (simulé) : il peut régler une commande, une réservation,
    une inscription, une souscription, un Booster ou un badge Vérifié.
    Ses effets ne s'appliquent qu'une fois (RG16).
    """

    class Purpose(models.TextChoices):
        ORDER = "order", "Commande"
        BOOKING = "booking", "Réservation"
        EVENT = "event", "Inscription à un événement"
        SUBSCRIPTION = "subscription", "Souscription à une offre"
        BOOSTER = "booster", "Booster"
        VERIFICATION = "verification", "Badge Vérifié"
        TEAM = "team", "Cotisation d'équipe"

    class Method(models.TextChoices):
        MTN = "mtn", "MTN Mobile Money"
        ORANGE = "orange", "Orange Money"
        CARD = "card", "Carte bancaire"

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SUCCEEDED = "succeeded", "Réussi"
        FAILED = "failed", "Échoué"
        CANCELLED = "cancelled", "Annulé"
        REFUNDED = "refunded", "Remboursé"

    reference = models.CharField(
        "référence", max_length=20, unique=True, default=generate_payment_reference, editable=False
    )
    payer = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="payeur", on_delete=models.PROTECT, related_name="payments"
    )
    beneficiary = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="bénéficiaire (pro)",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="payments_received",
        help_text="Vide quand MITRUN encaisse directement (Booster, badge Vérifié).",
    )
    activity = models.CharField("activité du pro", max_length=20, blank=True)
    purpose = models.CharField("objet", max_length=20, choices=Purpose.choices)
    description = models.CharField("libellé", max_length=200)
    amount = models.DecimalField(
        "montant (XAF)", max_digits=12, decimal_places=0, validators=[MinValueValidator(1)]
    )

    content_type = models.ForeignKey(ContentType, null=True, blank=True, on_delete=models.SET_NULL)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    target = GenericForeignKey("content_type", "object_id")
    franchise_object_id = models.PositiveBigIntegerField(
        "objet suivi pour le démarrage offert", null=True, blank=True
    )

    method = models.CharField("moyen de paiement", max_length=10, choices=Method.choices, blank=True)
    phone = models.CharField("numéro Mobile Money", max_length=20, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    return_url = models.CharField("page de retour", max_length=300, blank=True)

    created_at = models.DateTimeField("créé le", auto_now_add=True)
    paid_at = models.DateTimeField("payé le", null=True, blank=True)
    closed_at = models.DateTimeField("clôturé le", null=True, blank=True)
    refunded_at = models.DateTimeField("remboursé le", null=True, blank=True)
    refund_reason = models.CharField("motif du remboursement", max_length=255, blank=True)

    class Meta:
        verbose_name = "paiement"
        verbose_name_plural = "paiements"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["payer", "status"]),
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.reference} · {self.description}"

    @property
    def is_pending(self) -> bool:
        return self.status == self.Status.PENDING

    @property
    def is_mobile_money(self) -> bool:
        return self.method in (self.Method.MTN, self.Method.ORANGE)

    @property
    def masked_phone(self) -> str:
        digits = "".join(ch for ch in self.phone if ch.isdigit())
        return f"{digits[:2]}• ••• •{digits[-2:]}" if len(digits) >= 4 else ""
