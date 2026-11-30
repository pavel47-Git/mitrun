import secrets
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.payments.models import Payment


class PlatformSettings(models.Model):
    """
    Paramètres économiques, modifiables sans code par l'équipe.
    Une seule ligne (pk = 1), obtenue avec PlatformSettings.load().
    """

    commission_rate = models.DecimalField(
        "commission (%)", max_digits=5, decimal_places=2, default=Decimal("5.00"),
        validators=[MinValueValidator(0), MaxValueValidator(50)],
    )
    shop_free_sales = models.PositiveIntegerField("ventes offertes par boutique", default=10)
    coach_free_visits = models.PositiveIntegerField("visites offertes par coach", default=7)
    facility_free_visits = models.PositiveIntegerField("visites offertes par espace", default=7)
    booster_price = models.PositiveIntegerField("prix du Booster (XAF)", default=2500)
    verified_price = models.PositiveIntegerField("prix du badge Vérifié (XAF)", default=1250)
    referral_rate = models.DecimalField(
        "récompense de parrainage (%)", max_digits=5, decimal_places=2, default=Decimal("2.00"),
        validators=[MinValueValidator(0), MaxValueValidator(50)],
    )
    referral_cap = models.PositiveIntegerField("plafond du parrainage (XAF)", default=50000)
    month_days = models.PositiveSmallIntegerField(
        "durée d'un mois (jours)", default=30, validators=[MinValueValidator(1), MaxValueValidator(366)]
    )
    about_authors = models.TextField("auteurs (page À propos)", blank=True)
    about_story = models.TextField("histoire (page À propos)", blank=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "paramètres économiques"
        verbose_name_plural = "paramètres économiques"

    def __str__(self) -> str:
        return "Paramètres économiques"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "PlatformSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class LedgerEntry(models.Model):
    """Grand livre : une écriture par paiement réussi (brut, commission, net)."""

    class Kind(models.TextChoices):
        SALE = "sale", "Transaction d'un pro"
        PLATFORM = "platform", "Service MITRUN"

    payment = models.OneToOneField(Payment, verbose_name="paiement", on_delete=models.PROTECT, related_name="ledger_entry")
    kind = models.CharField("type", max_length=10, choices=Kind.choices)
    beneficiary = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="pro", null=True, blank=True,
        on_delete=models.PROTECT, related_name="ledger_entries",
    )
    activity = models.CharField("activité", max_length=20, blank=True)
    gross = models.DecimalField("brut (XAF)", max_digits=12, decimal_places=0)
    commission = models.DecimalField("commission (XAF)", max_digits=12, decimal_places=0)
    net = models.DecimalField("net pour le pro (XAF)", max_digits=12, decimal_places=0)
    commission_rate = models.DecimalField("taux appliqué (%)", max_digits=5, decimal_places=2)
    franchise_applied = models.BooleanField("démarrage offert appliqué", default=False)
    refunded_at = models.DateTimeField("remboursé le", null=True, blank=True)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "écriture du grand livre"
        verbose_name_plural = "grand livre"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.payment.reference} · brut {self.gross} · commission {self.commission}"


def generate_receipt_token() -> str:
    return secrets.token_hex(16)


class Receipt(models.Model):
    """Reçu numéroté MIT-AAAA-000123, vérifiable publiquement par QR code (RG17)."""

    number = models.CharField("numéro", max_length=20, unique=True)
    token = models.CharField("jeton de vérification", max_length=32, unique=True, default=generate_receipt_token)
    payment = models.OneToOneField(Payment, verbose_name="paiement", on_delete=models.PROTECT, related_name="receipt")
    object_label = models.CharField("objet", max_length=200)
    amount = models.DecimalField("montant (XAF)", max_digits=12, decimal_places=0)
    commission = models.DecimalField("commission (XAF)", max_digits=12, decimal_places=0, default=0)
    net = models.DecimalField("net (XAF)", max_digits=12, decimal_places=0, default=0)
    method_label = models.CharField("moyen de paiement", max_length=40)
    issued_at = models.DateTimeField("émis le", default=timezone.now)

    class Meta:
        verbose_name = "reçu"
        verbose_name_plural = "reçus"
        ordering = ["-issued_at"]

    def __str__(self) -> str:
        return self.number

    @property
    def verification_code(self) -> str:
        return self.token[:8].upper()

    @property
    def is_refunded(self) -> bool:
        return self.payment.status == Payment.Status.REFUNDED

    def can_view(self, user) -> bool:
        if not user.is_authenticated:
            return False
        return user.is_staff or user.pk in (self.payment.payer_id, self.payment.beneficiary_id)

    def can_view_commission(self, user) -> bool:
        return user.is_authenticated and (user.is_staff or user.pk == self.payment.beneficiary_id)


class ProClick(models.Model):
    """Visite unique d'un visiteur sur le profil d'un coach ou sur un espace (RG12)."""

    class Kind(models.TextChoices):
        COACH = "coach", "Profil de coach"
        FACILITY = "facility", "Espace sportif"

    kind = models.CharField("type", max_length=10, choices=Kind.choices)
    target_id = models.PositiveBigIntegerField("identifiant visité")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="pro", on_delete=models.CASCADE, related_name="pro_clicks"
    )
    visitor_key = models.CharField("visiteur", max_length=80)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "visite unique"
        verbose_name_plural = "visites uniques"
        constraints = [
            models.UniqueConstraint(fields=["kind", "target_id", "visitor_key"], name="unique_visit_per_visitor")
        ]
        indexes = [models.Index(fields=["kind", "target_id"])]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} #{self.target_id} · {self.visitor_key}"


class BoostSubscription(models.Model):
    """Période de Booster payée (cumulable : elle s'ajoute à la suite de la précédente, RG13)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="pro", on_delete=models.CASCADE, related_name="boosts")
    payment = models.OneToOneField(Payment, verbose_name="paiement", on_delete=models.PROTECT, related_name="boost")
    starts_at = models.DateTimeField("début")
    ends_at = models.DateTimeField("fin")
    is_cancelled = models.BooleanField("annulé (remboursé)", default=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "Booster"
        verbose_name_plural = "Boosters"
        ordering = ["-ends_at"]

    def __str__(self) -> str:
        return f"Booster {self.user} · {self.starts_at:%d/%m/%Y} → {self.ends_at:%d/%m/%Y}"


class VerificationRequest(models.Model):
    """Demande de badge Vérifié : payée, puis contrôlée à la main par l'équipe (RG14)."""

    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment", "En attente de paiement"
        PENDING = "pending", "En cours de vérification"
        APPROVED = "approved", "Accordé"
        REJECTED = "rejected", "Refusé et remboursé"
        CANCELLED = "cancelled", "Abandonnée"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="pro", on_delete=models.CASCADE, related_name="verification_requests"
    )
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.AWAITING_PAYMENT, db_index=True)
    payment = models.OneToOneField(
        Payment, verbose_name="paiement", null=True, blank=True, on_delete=models.PROTECT, related_name="verification"
    )
    paid_at = models.DateTimeField("payée le", null=True, blank=True)
    starts_at = models.DateTimeField("badge actif du", null=True, blank=True)
    ends_at = models.DateTimeField("badge actif jusqu'au", null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="traitée par", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="reviewed_verifications",
    )
    reviewed_at = models.DateTimeField("traitée le", null=True, blank=True)
    decision_message = models.TextField("message de décision", blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    # Calculée par la base : le pro tant que la demande est ouverte, vide sinon. La règle
    # d'unicité porte sur cette colonne, car MySQL n'accepte pas les index conditionnels.
    open_user = models.GeneratedField(
        expression=models.Case(models.When(status__in=["awaiting_payment", "pending"], then=models.F("user"))),
        output_field=models.BigIntegerField(null=True),
        db_persist=True,
        verbose_name="pro (demande ouverte)",
    )

    class Meta:
        verbose_name = "demande de badge Vérifié"
        verbose_name_plural = "badges Vérifié"
        ordering = ["-created_at"]
        constraints = [
            # Une seule demande ouverte par pro (voir open_user).
            models.UniqueConstraint(fields=["open_user"], name="one_open_verification_request")
        ]

    def __str__(self) -> str:
        return f"Vérifié · {self.user} · {self.get_status_display()}"


class ReferralReward(models.Model):
    """Récompense de parrainage : 2 % de la première transaction du filleul, plafonnée (RG15)."""

    class Status(models.TextChoices):
        AVAILABLE = "available", "Disponible"
        PAID = "paid", "Versée"
        REFUSED = "refused", "Refusée"
        CANCELLED = "cancelled", "Annulée"

    class PayoutMethod(models.TextChoices):
        MTN = "mtn", "MTN Mobile Money"
        ORANGE = "orange", "Orange Money"

    sponsor = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="parrain", on_delete=models.CASCADE, related_name="referral_rewards"
    )
    referee = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="filleul", on_delete=models.CASCADE, related_name="referral_reward_as_referee"
    )
    payment = models.ForeignKey(Payment, verbose_name="première transaction", on_delete=models.PROTECT, related_name="referral_rewards")
    amount = models.DecimalField("montant (XAF)", max_digits=12, decimal_places=0)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.AVAILABLE, db_index=True)
    payout_method = models.CharField("versement sur", max_length=10, choices=PayoutMethod.choices, blank=True)
    payout_phone = models.CharField("numéro de versement", max_length=20, blank=True)
    payout_reference = models.CharField("référence du versement", max_length=20, blank=True)
    refusal_reason = models.CharField("motif du refus", max_length=255, blank=True)
    requested_at = models.DateTimeField("demandée le", null=True, blank=True)
    paid_at = models.DateTimeField("versée le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)

    class Meta:
        verbose_name = "récompense de parrainage"
        verbose_name_plural = "parrainages"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.sponsor} ← {self.referee} · {self.amount} XAF · {self.get_status_display()}"
