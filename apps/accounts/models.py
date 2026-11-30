from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import IntegrityError, models, transaction

from .referral import REFERRAL_CODE_LENGTH, generate_referral_code

phone_validator = RegexValidator(
    regex=r"^\+?[0-9 ]{8,20}$",
    message="Saisissez un numéro de téléphone valide (chiffres et espaces, + facultatif).",
)


class User(AbstractUser):
    """
    Membre MITRUN. Un membre est toujours un sportif ; ses activités pro
    validées s'ajoutent à son compte personnel. Le champ ``role`` mémorise
    le mode actif dans lequel il navigue.
    """

    class Role(models.TextChoices):
        ATHLETE = "athlete", "Sportif"
        COACH = "coach", "Coach"
        FACILITY_MANAGER = "facility_manager", "Gestionnaire d'espace"
        SELLER = "seller", "Vendeur"
        ORGANIZER = "organizer", "Organisateur"

    email = models.EmailField("adresse e-mail", unique=True)
    phone = models.CharField(
        "téléphone", max_length=20, blank=True, validators=[phone_validator]
    )
    role = models.CharField(
        "mode actif", max_length=20, choices=Role.choices, default=Role.ATHLETE
    )
    referral_code = models.CharField(
        "code de parrainage",
        max_length=REFERRAL_CODE_LENGTH,
        unique=True,
        editable=False,
    )
    referred_by = models.ForeignKey(
        "self",
        verbose_name="parrain",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="referrals",
    )
    terms_accepted_at = models.DateTimeField(
        "conditions générales acceptées le", null=True, blank=True
    )
    terms_version = models.CharField(
        "version des conditions acceptées", max_length=20, blank=True
    )

    class Meta:
        verbose_name = "membre"
        verbose_name_plural = "membres"
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return self.username

    @property
    def is_personal_mode(self) -> bool:
        return self.role == self.Role.ATHLETE

    @property
    def display_name(self) -> str:
        """Nom affiché du profil, sinon le pseudo."""
        profile = getattr(self, "profile", None)
        if profile is not None and profile.display_name:
            return profile.display_name
        return self.username

    @property
    def initials(self) -> str:
        return (self.display_name or self.username or "?")[:1].upper()

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if self.referral_code:
            return super().save(*args, **kwargs)
        # Le code est unique : en cas de collision (très improbable), on réessaie.
        last_error = None
        for _ in range(10):
            self.referral_code = generate_referral_code()
            if type(self).objects.filter(referral_code=self.referral_code).exists():
                continue
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError as exc:
                if "referral_code" not in str(exc):
                    raise
                last_error = exc
        raise last_error or IntegrityError("Impossible de générer un code de parrainage unique.")


class LoginThrottle(models.Model):
    """
    Échecs de connexion par identifiant (pseudo ou e-mail saisi).
    Après 5 échecs, l'identifiant est bloqué 15 minutes (RG02).
    """

    identifier = models.CharField("identifiant saisi", max_length=254, unique=True)
    failures = models.PositiveSmallIntegerField("échecs consécutifs", default=0)
    last_failure_at = models.DateTimeField("dernier échec", null=True, blank=True)
    locked_until = models.DateTimeField("bloqué jusqu'à", null=True, blank=True)

    class Meta:
        verbose_name = "blocage de connexion"
        verbose_name_plural = "blocages de connexion"

    def __str__(self) -> str:
        return self.identifier
