from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Journal d'audit : connexions, validations, paiements, actions du back-office."""

    class Action(models.TextChoices):
        LOGIN = "login", "Connexion"
        LOGIN_FAILED = "login_failed", "Échec de connexion"
        LOCKOUT = "lockout", "Blocage de connexion"
        LOGOUT = "logout", "Déconnexion"
        REGISTER = "register", "Inscription"
        ROLE_SWITCH = "role_switch", "Changement de compte"
        PRO_DECISION = "pro_decision", "Décision sur une demande pro"
        VERIFICATION_DECISION = "verification_decision", "Décision sur un badge Vérifié"
        PAYMENT = "payment", "Paiement"
        CREATE = "create", "Création"
        UPDATE = "update", "Modification"
        DELETE = "delete", "Suppression"
        OTHER = "other", "Autre"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="auteur",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField("action", max_length=32, choices=Action.choices, db_index=True)
    target_type = models.CharField("type de cible", max_length=100, blank=True)
    target_id = models.CharField("identifiant de la cible", max_length=64, blank=True)
    target_repr = models.CharField("cible", max_length=255, blank=True)
    message = models.CharField("message", max_length=255, blank=True)
    metadata = models.JSONField("détails", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    user_agent = models.CharField("navigateur", max_length=255, blank=True)
    created_at = models.DateTimeField("date", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "entrée du journal d'audit"
        verbose_name_plural = "journal d'audit"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["action", "created_at"])]

    def __str__(self) -> str:
        who = self.actor.username if self.actor_id else "système"
        return f"{self.get_action_display()} · {who} · {self.created_at:%d/%m/%Y %H:%M}"


class ReminderLog(models.Model):
    """Trace des rappels envoyés : chaque rappel ne part qu'une fois par membre (RG18)."""

    class Kind(models.TextChoices):
        BOOKING = "booking", "Veille d'une réservation"
        EVENT = "event", "Veille d'un événement"
        SUBSCRIPTION = "subscription", "Fin d'abonnement dans 3 jours"
        BOOSTER = "booster", "Fin du Booster dans 3 jours"
        VERIFIED = "verified", "Fin du badge Vérifié dans 3 jours"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="reminders")
    kind = models.CharField("rappel", max_length=20, choices=Kind.choices)
    object_key = models.CharField("objet", max_length=80)
    sent_at = models.DateTimeField("envoyé le", auto_now_add=True)

    class Meta:
        verbose_name = "rappel envoyé"
        verbose_name_plural = "rappels envoyés"
        ordering = ["-sent_at"]
        constraints = [models.UniqueConstraint(fields=["user", "kind", "object_key"], name="one_reminder_per_object")]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} · {self.user} · {self.object_key}"


def site_upload_to(instance, filename):
    import os
    import uuid

    from django.utils import timezone

    extension = os.path.splitext(filename)[1].lower() or ".bin"
    return f"site/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{extension}"


class SiteAsset(models.Model):
    """
    Visuels du site modifiables sans code (logo, image de connexion, visuel de
    l'accueil, vidéo Booster, photo À propos, images par défaut). Sans fichier
    envoyé, le site utilise l'image fournie avec MITRUN.
    """

    class Key(models.TextChoices):
        LOGO = "logo", "Logo"
        AUTH_IMAGE = "auth_image", "Image des fenêtres de connexion"
        HOME_VISUAL = "home_visual", "Grand visuel de l'accueil"
        BOOSTER_VIDEO = "booster_video", "Vidéo de la carte Booster"
        BOOSTER_POSTER = "booster_poster", "Image d'attente de la vidéo Booster"
        ABOUT_PHOTO = "about_photo", "Photo de la page À propos"
        DEFAULT_FACILITY = "default_facility", "Image par défaut des espaces"
        DEFAULT_EVENT = "default_event", "Image par défaut des événements"

    key = models.CharField("emplacement", max_length=30, choices=Key.choices, unique=True)
    file = models.FileField("fichier", upload_to=site_upload_to)
    alt = models.CharField("texte alternatif", max_length=200, blank=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "visuel du site"
        verbose_name_plural = "visuels du site"
        ordering = ["key"]

    def __str__(self) -> str:
        return self.get_key_display()

    @property
    def is_video(self) -> bool:
        return self.key == self.Key.BOOSTER_VIDEO

    def clean(self):
        from .validators import inspect_upload

        if self.file and not getattr(self.file, "_committed", True):
            inspect_upload(self.file, "video" if self.is_video else "image")


class SiteBanner(models.Model):
    """Bannière facultative en tête d'une page de liste (coachs, espaces, boutique…)."""

    class Page(models.TextChoices):
        COACHES = "coachs", "Coachs"
        FACILITIES = "espaces", "Espaces"
        SHOP = "boutique", "Boutique"
        COMMUNITIES = "communautes", "Communautés"
        EVENTS = "evenements", "Événements"
        POSTS = "publications", "Publications"

    page = models.CharField("page", max_length=20, choices=Page.choices, unique=True)
    image = models.ImageField("image (3:1)", upload_to=site_upload_to)
    title = models.CharField("titre", max_length=120, blank=True)
    text = models.CharField("texte", max_length=255, blank=True)
    is_active = models.BooleanField("affichée", default=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "bannière de page"
        verbose_name_plural = "bannières des pages"
        ordering = ["page"]

    def __str__(self) -> str:
        return self.get_page_display()


class FeaturedItem(models.Model):
    """Élément « À la une » de l'accueil, choisi par l'équipe."""

    label = models.CharField("étiquette", max_length=40, blank=True, help_text="ex. Nouveau, Partenaire, Événement")
    title = models.CharField("titre", max_length=120)
    text = models.CharField("texte", max_length=255, blank=True)
    image = models.ImageField("image (16:10)", upload_to=site_upload_to)
    url = models.CharField("lien", max_length=300, help_text="Adresse interne (/evenements/…) ou externe (https://…).")
    position = models.PositiveSmallIntegerField("ordre", default=0)
    is_active = models.BooleanField("affiché", default=True)
    starts_at = models.DateTimeField("à partir du", null=True, blank=True)
    ends_at = models.DateTimeField("jusqu'au", null=True, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "élément à la une"
        verbose_name_plural = "éléments à la une"
        ordering = ["position", "-created_at"]

    def __str__(self) -> str:
        return self.title

    @property
    def is_external(self) -> bool:
        return self.url.startswith(("http://", "https://"))


class ContactMessage(models.Model):
    """Message envoyé depuis le formulaire de contact (pied de page, page Contact)."""

    name = models.CharField("nom", max_length=80)
    email = models.EmailField("e-mail")
    phone = models.CharField("téléphone", max_length=20, blank=True)
    subject = models.CharField("objet", max_length=120, blank=True)
    message = models.TextField("message", max_length=3000)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", null=True, blank=True, on_delete=models.SET_NULL, related_name="contact_messages")
    ip_address = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    is_handled = models.BooleanField("traité", default=False)
    created_at = models.DateTimeField("reçu le", auto_now_add=True)

    class Meta:
        verbose_name = "message de contact"
        verbose_name_plural = "messages de contact"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} · {self.subject or self.message[:40]}"
