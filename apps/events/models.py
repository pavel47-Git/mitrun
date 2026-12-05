from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from apps.core.constants import SPORTS
from apps.core.images import dated_upload_path
from apps.payments.models import Payment


def event_cover_upload_to(instance, filename):
    return dated_upload_path("evenements")


class SportEvent(models.Model):
    """
    Événement (cahier des charges 9.1) : titre, sport, ville, date, description,
    places, prix éventuel ; brouillon, publié, annulé, terminé.
    """

    COVER_RATIO = 1.6
    COVER_WIDTH = 1600
    MIN_PRICE = 100

    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        PUBLISHED = "published", "Publié"
        CANCELLED = "cancelled", "Annulé"
        FINISHED = "finished", "Terminé"

    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="organisateur", on_delete=models.PROTECT, related_name="events_organized")
    title = models.CharField("titre", max_length=120)
    slug = models.SlugField("adresse", max_length=140, unique=True)
    sport = models.CharField("sport", max_length=30, choices=SPORTS)
    city = models.CharField("ville", max_length=80)
    venue = models.CharField("lieu", max_length=200, help_text="Stade, salle, point de départ…")
    starts_at = models.DateTimeField("début", db_index=True)
    ends_at = models.DateTimeField("fin", null=True, blank=True)
    description = models.TextField("description", max_length=4000)
    capacity = models.PositiveIntegerField("places", validators=[MinValueValidator(1), MaxValueValidator(100000)])
    price = models.PositiveIntegerField("prix (XAF)", default=0, help_text="0 pour un événement gratuit ; sinon 100 XAF minimum.")
    cover = models.ImageField("photo de couverture", upload_to=event_cover_upload_to, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    cancel_reason = models.CharField("motif d'annulation", max_length=255, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "événement"
        verbose_name_plural = "événements"
        ordering = ["starts_at"]

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:120] or "evenement"
            slug, n = base, 2
            while SportEvent.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("events:detail", args=[self.slug])

    @property
    def is_free(self) -> bool:
        return self.price == 0

    @property
    def is_published(self) -> bool:
        return self.status == self.Status.PUBLISHED

    @property
    def is_upcoming(self) -> bool:
        return self.starts_at > timezone.now()

    @property
    def end(self):
        return self.ends_at or self.starts_at

    @property
    def left(self) -> int | None:
        """Places restantes, quand la liste a annoté « taken » (inscriptions qui occupent une place)."""
        taken = getattr(self, "taken", None)
        return None if taken is None else max(0, self.capacity - taken)

    @property
    def fill_percent(self) -> int:
        taken = getattr(self, "taken", 0) or 0
        return min(100, round(100 * taken / self.capacity)) if self.capacity else 0


class EventRegistration(models.Model):
    """Inscription d'un membre ; payante, elle est confirmée au paiement (30 minutes pour payer)."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente de paiement"
        CONFIRMED = "confirmed", "Confirmée"
        CANCELLED = "cancelled", "Annulée"
        REFUNDED = "refunded", "Annulée et remboursée"

    class CancelledBy(models.TextChoices):
        MEMBER = "member", "Le membre"
        ORGANIZER = "organizer", "L'organisateur"
        SYSTEM = "system", "MITRUN"

    event = models.ForeignKey(SportEvent, verbose_name="événement", on_delete=models.PROTECT, related_name="registrations")
    member = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.PROTECT, related_name="event_registrations")
    payment = models.OneToOneField(
        Payment, verbose_name="paiement", null=True, blank=True, on_delete=models.PROTECT, related_name="event_registration"
    )
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    price = models.PositiveIntegerField("prix payé (XAF)", default=0)
    cancelled_by = models.CharField("annulée par", max_length=10, choices=CancelledBy.choices, blank=True)
    created_at = models.DateTimeField("inscrit le", auto_now_add=True)
    confirmed_at = models.DateTimeField("confirmée le", null=True, blank=True)
    cancelled_at = models.DateTimeField("annulée le", null=True, blank=True)
    # Calculée par la base : le membre tant que l'inscription est active, vide sinon. La règle
    # d'unicité porte sur cette colonne, car MySQL n'accepte pas les index conditionnels.
    active_member = models.GeneratedField(
        expression=models.Case(models.When(status__in=["pending", "confirmed"], then=models.F("member"))),
        output_field=models.BigIntegerField(null=True),
        db_persist=True,
        verbose_name="membre (inscription active)",
    )

    class Meta:
        verbose_name = "inscription"
        verbose_name_plural = "inscriptions"
        ordering = ["-created_at"]
        constraints = [
            # Une seule inscription active par membre et par événement (voir active_member).
            models.UniqueConstraint(fields=["event", "active_member"], name="one_active_registration_per_event")
        ]

    def __str__(self) -> str:
        return f"{self.member} · {self.event} · {self.get_status_display()}"

    @property
    def is_active(self) -> bool:
        return self.status in (self.Status.PENDING, self.Status.CONFIRMED)


class FeaturedEventQuerySet(models.QuerySet):
    def running(self, now=None):
        """Mises en avant dont la période d'affichage est en cours."""
        now = now or timezone.now()
        return self.filter(starts_at__lte=now, ends_at__gt=now)


class FeaturedEvent(models.Model):
    """
    Événement placé à la main par l'équipe dans la section « Événements » de l'accueil,
    pour une période donnée. Prioritaire sur la sélection automatique (Boostés, puis
    événements les plus proches) ; à la fin de la période, il quitte la sélection tout seul.
    """

    SLOTS = 4

    class State(models.TextChoices):
        SCHEDULED = "scheduled", "Programmé"
        RUNNING = "running", "Affiché"
        EXPIRED = "expired", "Expiré"
        UNAVAILABLE = "unavailable", "Événement indisponible"

    event = models.ForeignKey(SportEvent, verbose_name="événement", on_delete=models.CASCADE, related_name="home_features")
    position = models.PositiveSmallIntegerField(
        "priorité",
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(SLOTS)],
        help_text="1 = première carte. À priorité égale, la mise en avant la plus ancienne passe devant.",
    )
    starts_at = models.DateTimeField("début d'affichage", default=timezone.now)
    ends_at = models.DateTimeField("fin d'affichage")
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="ajouté par", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField("ajouté le", auto_now_add=True)

    objects = FeaturedEventQuerySet.as_manager()

    class Meta:
        verbose_name = "événement à l'accueil"
        verbose_name_plural = "événements à l'accueil"
        ordering = ["position", "starts_at", "pk"]

    def __str__(self) -> str:
        return f"{self.event} · accueil"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "La fin d'affichage doit suivre le début."})

    @property
    def state(self) -> str:
        now = timezone.now()
        if self.ends_at <= now:
            return self.State.EXPIRED
        event = self.event
        if event.status != SportEvent.Status.PUBLISHED or event.starts_at <= now or not event.organizer.is_active:
            return self.State.UNAVAILABLE
        if self.starts_at > now:
            return self.State.SCHEDULED
        return self.State.RUNNING

    def get_state_display(self) -> str:
        return self.State(self.state).label
