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


class DisplayMode(models.TextChoices):
    """Rendu d'une image sur le site. Le fichier n'est jamais modifié : seul l'affichage change (filtre CSS)."""

    COLOR = "color", "Couleur"
    MONO = "mono", "Noir et blanc"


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
        # Images fixes des gabarits, gérables depuis la médiathèque (même principe).
        FOOTER_PHOTO = "footer_photo", "Photo du pied de page"
        HOME_AVATAR_1 = "home_avatar_1", "Accueil · pastille 1"
        HOME_AVATAR_2 = "home_avatar_2", "Accueil · pastille 2"
        HOME_AVATAR_3 = "home_avatar_3", "Accueil · pastille 3"
        DASHBOARD_COVER = "dashboard_cover", "Bandeau de l'espace personnel"
        DEFAULT_PROFILE_COVER = "default_profile_cover", "Bannière par défaut des profils"
        DEFAULT_MEMBER_PHOTO = "default_member_photo", "Photo par défaut des cartes membres"
        DEFAULT_COACH = "default_coach", "Fond par défaut des cartes coach"
        PRO_APPLY = "pro_apply", "Illustration « Devenir pro »"
        SHOP_HERO = "shop_hero", "Bandeau de la boutique"
        DEFAULT_OFFER = "default_offer", "Image par défaut des offres de coach"
        OG_IMAGE = "og_image", "Image de partage des liens"

    # Emplacements affichés en noir et blanc par la direction artistique de MITRUN,
    # tant que l'équipe n'a pas choisi un autre mode.
    MONO_BY_DEFAULT = frozenset({
        "auth_image", "home_visual", "about_photo", "default_facility", "default_event",
        "footer_photo", "home_avatar_1", "home_avatar_2", "home_avatar_3", "dashboard_cover",
        "default_profile_cover", "default_member_photo", "default_coach", "pro_apply", "default_offer",
    })

    key = models.CharField("emplacement", max_length=30, choices=Key.choices, unique=True)
    file = models.FileField(
        "fichier", upload_to=site_upload_to, blank=True,
        help_text="Vide : le site utilise l'image d'origine fournie avec MITRUN.",
    )
    alt = models.CharField("texte alternatif", max_length=200, blank=True)
    display_mode = models.CharField(
        "mode d'affichage", max_length=5, choices=DisplayMode.choices, blank=True, default="",
        help_text="Vide : le rendu prévu par MITRUN pour cet emplacement.",
    )
    previous_version = models.ForeignKey(
        "SiteAssetVersion", verbose_name="version précédente", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
        help_text="Ce que « Annuler le dernier changement » remet en ligne (vide : l'original).",
    )
    can_undo = models.BooleanField("changement annulable", default=False)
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

    @classmethod
    def default_mode(cls, key: str) -> str:
        return DisplayMode.MONO if key in cls.MONO_BY_DEFAULT else DisplayMode.COLOR

    @property
    def effective_mode(self) -> str:
        return self.display_mode or self.default_mode(self.key)

    @property
    def current_version(self):
        """Version en ligne, ou None quand le site affiche l'original."""
        if not self.file:
            return None
        return self.versions.filter(file=self.file.name).first()

    def clean(self):
        from .validators import inspect_upload

        if self.file and not getattr(self.file, "_committed", True):
            inspect_upload(self.file, "video" if self.is_video else "image")


class SiteAssetVersion(models.Model):
    """
    Médiathèque : chaque fichier envoyé pour un visuel du site est gardé ici. Remplacer
    un visuel ne supprime jamais l'ancien fichier : on peut le remettre en ligne à tout moment.
    """

    asset = models.ForeignKey(SiteAsset, verbose_name="visuel", on_delete=models.CASCADE, related_name="versions")
    file = models.FileField("fichier", upload_to=site_upload_to)
    alt = models.CharField("texte alternatif", max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="envoyé par", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    created_at = models.DateTimeField("envoyé le", auto_now_add=True)

    class Meta:
        verbose_name = "version d'un visuel"
        verbose_name_plural = "versions des visuels"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.asset} · {self.created_at:%d/%m/%Y %H:%M}"


class ImageDisplay(models.Model):
    """
    Mode d'affichage (couleur ou noir et blanc) choisi par l'équipe pour une image
    d'un élément du site : photo d'un coach, couverture d'un événement, bannière…
    Repéré par le modèle, le numéro de l'élément et le nom du champ image, il reste
    valable quand l'image est remplacée.
    """

    content_type = models.ForeignKey("contenttypes.ContentType", verbose_name="type d'élément", on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField("numéro de l'élément")
    field_name = models.CharField("champ image", max_length=60)
    mode = models.CharField("mode d'affichage", max_length=5, choices=DisplayMode.choices, default=DisplayMode.COLOR)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="modifié par", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "mode d'affichage d'une image"
        verbose_name_plural = "modes d'affichage des images"
        constraints = [
            models.UniqueConstraint(fields=["content_type", "object_id", "field_name"], name="one_display_mode_per_image"),
        ]

    def __str__(self) -> str:
        return f"{self.content_type.model} n° {self.object_id} · {self.field_name} · {self.get_mode_display()}"


class ImageSlot(models.Model):
    """
    Historique d'une image d'un élément du site (couverture d'un événement, photo d'un
    produit, bannière de page…) remplacée depuis le back-office. Repérée comme
    ImageDisplay (modèle, numéro, champ). L'image d'origine de l'élément est notée à
    la première modification : on peut toujours y revenir.
    """

    content_type = models.ForeignKey("contenttypes.ContentType", verbose_name="type d'élément", on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField("numéro de l'élément")
    field_name = models.CharField("champ image", max_length=60)
    original_name = models.CharField(
        "image d'origine", max_length=255, blank=True,
        help_text="Fichier en ligne avant la première modification (vide : image par défaut du site).",
    )
    previous_name = models.CharField(
        "image précédente", max_length=255, blank=True,
        help_text="Ce que « Annuler le dernier changement » remet en ligne (vide : image par défaut du site).",
    )
    can_undo = models.BooleanField("changement annulable", default=False)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "historique d'une image"
        verbose_name_plural = "historiques des images"
        constraints = [
            models.UniqueConstraint(fields=["content_type", "object_id", "field_name"], name="one_image_slot_per_image"),
        ]

    def __str__(self) -> str:
        return f"{self.content_type.model} n° {self.object_id} · {self.field_name}"


class ImageVersion(models.Model):
    """Fichier envoyé pour une image d'un élément. Jamais supprimé automatiquement."""

    slot = models.ForeignKey(ImageSlot, verbose_name="image", on_delete=models.CASCADE, related_name="versions")
    name = models.CharField("fichier", max_length=255)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="envoyé par", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    created_at = models.DateTimeField("envoyé le", auto_now_add=True)

    class Meta:
        verbose_name = "version d'une image"
        verbose_name_plural = "versions des images"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.slot} · {self.created_at:%d/%m/%Y %H:%M}"

    @property
    def url(self) -> str:
        from django.core.files.storage import default_storage

        return default_storage.url(self.name) if self.name else ""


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


class AboutAuthor(models.Model):
    """Carte « Les auteurs » de la page Découvrir Mitrun : photo, nom, rôle et courte présentation."""

    # Portraits en noir et blanc tant que l'équipe ne choisit pas la couleur (back-office).
    DISPLAY_DEFAULTS = {"photo": "mono"}

    first_name = models.CharField("prénom", max_length=60)
    last_name = models.CharField("nom", max_length=60, blank=True, help_text="Affiché en majuscules sur la carte.")
    role = models.CharField("rôle", max_length=120, blank=True, help_text="ex. Co-fondateur et directeur technique")
    bio = models.CharField("présentation", max_length=220, blank=True, help_text="Une ou deux phrases (220 caractères au plus).")
    photo = models.ImageField(
        "photo (portrait carré)", upload_to=site_upload_to, blank=True,
        help_text="Portrait cadré sur le visage. Sans photo, la carte affiche l'initiale.",
    )
    position = models.PositiveSmallIntegerField("ordre", default=0, help_text="Les plus petits numéros d'abord.")
    is_active = models.BooleanField("affiché", default=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "auteur"
        verbose_name_plural = "auteurs (page Découvrir Mitrun)"
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.full_name

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def initial(self) -> str:
        return (self.first_name or self.last_name or "?")[:1].upper()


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
