from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.constants import SPORTS


class Activity(models.TextChoices):
    """Activités professionnelles (mêmes valeurs que les modes de User.role)."""

    COACH = "coach", "Coach"
    FACILITY_MANAGER = "facility_manager", "Gestionnaire d'espace"
    SELLER = "seller", "Vendeur"
    ORGANIZER = "organizer", "Organisateur"


class ProfessionalApplication(models.Model):
    """Demande d'activité professionnelle, validée manuellement par l'équipe (RG03)."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        APPROVED = "approved", "Acceptée"
        REJECTED = "rejected", "Refusée"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="membre",
        on_delete=models.CASCADE,
        related_name="pro_applications",
    )
    activity = models.CharField("activité", max_length=20, choices=Activity.choices)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)

    # Champs adaptés à l'activité (vides quand ils ne s'appliquent pas).
    discipline = models.CharField("discipline", max_length=30, choices=SPORTS, blank=True)
    experience_years = models.PositiveSmallIntegerField(
        "années d'expérience", null=True, blank=True, validators=[MaxValueValidator(60)]
    )
    zone = models.CharField("zone d'intervention", max_length=120, blank=True)
    hourly_rate = models.PositiveIntegerField(
        "tarif horaire (XAF)", null=True, blank=True, validators=[MinValueValidator(100)]
    )
    structure_name = models.CharField("nom de la structure", max_length=120, blank=True)
    city = models.CharField("ville", max_length=80, blank=True)
    phone = models.CharField("téléphone professionnel", max_length=20, blank=True)
    description = models.TextField("présentation", max_length=1500)
    useful_links = models.TextField("liens utiles", blank=True)

    accepted_pro_terms_at = models.DateTimeField("conditions pro acceptées le")
    pro_terms_version = models.CharField("version des conditions pro", max_length=20)
    # Calculée par la base : le membre tant que la demande est en attente, vide sinon. La règle
    # d'unicité porte sur cette colonne, car MySQL n'accepte pas les index conditionnels.
    pending_user = models.GeneratedField(
        expression=models.Case(models.When(status="pending", then=models.F("user"))),
        output_field=models.BigIntegerField(null=True),
        db_persist=True,
        verbose_name="membre (demande en attente)",
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="traitée par",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_pro_applications",
    )
    reviewed_at = models.DateTimeField("traitée le", null=True, blank=True)
    decision_message = models.TextField("message de décision", blank=True)
    created_at = models.DateTimeField("envoyée le", auto_now_add=True)

    class Meta:
        verbose_name = "demande pro"
        verbose_name_plural = "demandes pro"
        ordering = ["-created_at"]
        constraints = [
            # Une seule demande en attente par activité (voir pending_user).
            models.UniqueConstraint(fields=["pending_user", "activity"], name="one_pending_application_per_activity")
        ]

    def __str__(self) -> str:
        return f"{self.user} · {self.get_activity_display()} · {self.get_status_display()}"

    @property
    def links(self) -> list[str]:
        return [line.strip() for line in self.useful_links.splitlines() if line.strip()]

    @property
    def is_pending(self) -> bool:
        return self.status == self.Status.PENDING


class ProProfileBase(models.Model):
    """Champs communs aux quatre profils professionnels."""

    application = models.OneToOneField(
        ProfessionalApplication,
        verbose_name="demande d'origine",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    city = models.CharField("ville", max_length=80, blank=True)
    phone = models.CharField("téléphone professionnel", max_length=20, blank=True)
    description = models.TextField("présentation", blank=True)
    useful_links = models.TextField("liens utiles", blank=True)
    is_active = models.BooleanField(
        "active", default=True, help_text="Décochez pour suspendre l'activité sans la supprimer."
    )
    validated_at = models.DateTimeField("validée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    activity: str = ""
    icon: str = "user"

    class Meta:
        abstract = True

    @property
    def links(self) -> list[str]:
        return [line.strip() for line in self.useful_links.splitlines() if line.strip()]


class CoachProfile(ProProfileBase):
    icon = "stopwatch"
    activity = Activity.COACH
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="coach_profile"
    )
    discipline = models.CharField("discipline", max_length=30, choices=SPORTS)
    experience_years = models.PositiveSmallIntegerField("années d'expérience", default=0)
    zone = models.CharField("zone d'intervention", max_length=120, blank=True)
    hourly_rate = models.PositiveIntegerField("tarif horaire (XAF)", null=True, blank=True)

    class Meta:
        verbose_name = "profil coach"
        verbose_name_plural = "profils coachs"

    def __str__(self) -> str:
        return f"Coach {self.user} · {self.get_discipline_display()}"

    @property
    def headline(self) -> str:
        return self.get_discipline_display()


class FacilityManagerProfile(ProProfileBase):
    icon = "pitch"
    activity = Activity.FACILITY_MANAGER
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="membre",
        on_delete=models.CASCADE,
        related_name="facility_manager_profile",
    )
    structure_name = models.CharField("nom de la structure", max_length=120)

    class Meta:
        verbose_name = "profil gestionnaire d'espace"
        verbose_name_plural = "profils gestionnaires d'espace"

    def __str__(self) -> str:
        return f"{self.structure_name} ({self.user})"

    @property
    def headline(self) -> str:
        return self.structure_name


class SellerProfile(ProProfileBase):
    icon = "store"
    activity = Activity.SELLER
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="seller_profile"
    )
    business_name = models.CharField("nom de la boutique", max_length=120)

    class Meta:
        verbose_name = "profil vendeur"
        verbose_name_plural = "profils vendeurs"

    def __str__(self) -> str:
        return f"{self.business_name} ({self.user})"

    @property
    def headline(self) -> str:
        return self.business_name


class OrganizerProfile(ProProfileBase):
    icon = "trophy"
    activity = Activity.ORGANIZER
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="organizer_profile"
    )
    organization_name = models.CharField("nom de l'organisation", max_length=120)

    class Meta:
        verbose_name = "profil organisateur"
        verbose_name_plural = "profils organisateurs"

    def __str__(self) -> str:
        return f"{self.organization_name} ({self.user})"

    @property
    def headline(self) -> str:
        return self.organization_name


PROFILE_MODELS = {
    Activity.COACH: CoachProfile,
    Activity.FACILITY_MANAGER: FacilityManagerProfile,
    Activity.SELLER: SellerProfile,
    Activity.ORGANIZER: OrganizerProfile,
}
