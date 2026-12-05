"""
Formulaires du back-office, construits à partir du registre des sections.

- Un membre se désigne par son pseudo (champ texte) plutôt que par une liste
  de milliers de noms.
- Une relation vers une table volumineuse se saisit par son numéro.
- Chaque fichier envoyé passe par le contrôle de signature réelle, et les
  photos sont réenregistrées en JPEG propre.
- Seul un super-administrateur peut donner ou retirer l'accès à l'équipe.
"""

from datetime import timedelta

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.files.uploadedfile import UploadedFile
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.assets import mode_for, set_mode
from apps.core.images import normalize_image
from apps.core.models import DisplayMode, SiteAsset
from apps.core.validators import inspect_upload
from apps.events.models import FeaturedEvent, SportEvent
from apps.finance.models import PlatformSettings

User = get_user_model()

LARGE_TABLE = 200
STAFF_ONLY_FIELDS = ("is_staff", "is_superuser")
DATETIME_FORMAT = "%Y-%m-%dT%H:%M"
IMAGE_MAX_WIDTH = 1920
DISPLAY_SUFFIX = "__display"
DISPLAY_HELP = "Seul l'affichage change : le fichier original reste intact. Tu peux revenir à la couleur à tout moment."


class DisplayModeField(forms.ChoiceField):
    """Choix « Couleur » / « Noir et blanc » d'une image, en deux boutons."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label", "Mode d'affichage")
        kwargs.setdefault("choices", DisplayMode.choices)
        kwargs.setdefault("widget", forms.RadioSelect)
        kwargs.setdefault("help_text", DISPLAY_HELP)
        kwargs.setdefault("required", False)  # absent de l'envoi : mode inchangé
        super().__init__(*args, **kwargs)


class MemberField(forms.CharField):
    """Saisie d'un membre par son pseudo (@ facultatif)."""

    def __init__(self, *args, queryset=None, **kwargs):
        self.queryset = queryset if queryset is not None else User.objects.all()
        kwargs.setdefault("widget", forms.TextInput(attrs={"placeholder": "pseudo du membre", "autocomplete": "off"}))
        super().__init__(*args, **kwargs)

    def prepare_value(self, value):
        if isinstance(value, User):
            return value.username
        if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
            member = User.objects.filter(pk=int(value)).only("username").first()
            return member.username if member else value
        return value

    def clean(self, value):
        value = super().clean(value)
        username = (value or "").strip().lstrip("@")
        if not username:
            return None
        member = self.queryset.filter(username__iexact=username).first()
        if member is None:
            raise forms.ValidationError(f"Aucun membre « @{username} ».")
        return member


def _formfield(model_field: models.Field, **kwargs):
    if isinstance(model_field, (models.ForeignKey, models.OneToOneField)):
        related = model_field.related_model
        required = not model_field.blank
        if related is User:
            return MemberField(label=model_field.verbose_name.capitalize(), required=required, help_text="Pseudo du membre.")
        field = model_field.formfield(**kwargs)
        if related._default_manager.count() > LARGE_TABLE:
            field.widget = forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "numéro"})
            field.help_text = f"Numéro de l'élément ({related._meta.verbose_name})."
        return field
    if isinstance(model_field, models.DateTimeField):
        return forms.DateTimeField(
            label=model_field.verbose_name.capitalize(),
            required=not model_field.blank,
            input_formats=[DATETIME_FORMAT, "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"],
            widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
            help_text=model_field.help_text,
        )
    if isinstance(model_field, models.DateField):
        return forms.DateField(
            label=model_field.verbose_name.capitalize(),
            required=not model_field.blank,
            widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        )
    if isinstance(model_field, models.FileField):
        return forms.FileField(
            label=model_field.verbose_name.capitalize(),
            required=False,
            widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp,video/mp4,video/webm"}),
            help_text=model_field.help_text or "Laisse vide pour garder le fichier actuel.",
        )
    if isinstance(model_field, models.TextField):
        kwargs.setdefault("widget", forms.Textarea(attrs={"rows": 4}))
    field = model_field.formfield(**kwargs)
    if field is not None and field.label:
        field.label = str(field.label)[:1].upper() + str(field.label)[1:]
    return field


class SectionForm(forms.ModelForm):
    """Base des formulaires générés : contrôle des fichiers et champs réservés."""

    section = None

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user is None or not user.is_superuser:
            for name in STAFF_ONLY_FIELDS:
                self.fields.pop(name, None)
        for name, field in self.fields.items():
            model_field = self._model_field(name)
            if isinstance(model_field, models.FileField) and not model_field.blank and not (
                self.instance.pk and getattr(self.instance, name)
            ):
                field.required = True
                field.help_text = "Obligatoire."
        self._add_display_fields()

    # --- Mode d'affichage des images ----------------------------------------------------------

    def _add_display_fields(self):
        """Ajoute, juste après chaque champ image, le choix « Couleur » / « Noir et blanc »."""
        self.display_fields = {}  # nom du champ de mode -> nom du champ image
        ordered = {}
        for name, field in self.fields.items():
            ordered[name] = field
            if isinstance(self._model_field(name), models.ImageField):
                display_name = f"{name}{DISPLAY_SUFFIX}"
                ordered[display_name] = DisplayModeField(initial=mode_for(self.instance, name))
                self.display_fields[display_name] = name
        self.fields = ordered

    def display_field_for(self, image_name: str):
        name = f"{image_name}{DISPLAY_SUFFIX}"
        return self[name] if name in self.fields else None

    def _save_display_modes(self, obj):
        self.display_changes = {}
        labels = dict(DisplayMode.choices)
        for display_name, image_name in self.display_fields.items():
            mode = self.cleaned_data.get(display_name)
            if not mode or display_name not in self.changed_data:
                continue
            before = mode_for(obj, image_name)
            if set_mode(obj, image_name, mode, self.user):
                label = f"{image_name} (mode d'affichage)"
                self.display_changes[label] = [str(labels.get(before, before)), str(labels.get(mode, mode))]

    def save(self, commit=True):
        obj = super().save(commit=commit)
        self.display_changes = {}
        if commit:
            self._save_display_modes(obj)
        else:
            save_m2m = self.save_m2m

            def save_all():
                save_m2m()
                self._save_display_modes(self.instance)

            self.save_m2m = save_all
        return obj

    def _model_field(self, name):
        try:
            return self._meta.model._meta.get_field(name)
        except Exception:  # noqa: BLE001
            return None

    def _clean_upload(self, name, upload):
        kind = (self.section.file_kinds.get(name) if self.section else None) or "image"
        inspect_upload(upload, kind)
        if kind == "image" and not getattr(upload, "name", "").lower().endswith(".gif"):
            return normalize_image(upload, max_width=IMAGE_MAX_WIDTH)
        return upload

    def clean(self):
        cleaned = super().clean()
        for name, field in self.fields.items():
            if isinstance(field, forms.FileField) and isinstance(cleaned.get(name), UploadedFile):
                try:
                    cleaned[name] = self._clean_upload(name, cleaned[name])
                except forms.ValidationError as error:
                    self.add_error(name, error)
        return cleaned


def section_form_class(section, *, creating: bool):
    custom = section.create_form_class if creating and section.create_form_class else section.form_class
    if custom is not None:
        return custom
    names = list(section.create_fields if creating and section.create_fields is not None else section.fields)
    form_class = forms.modelform_factory(
        section.model, form=SectionForm, fields=names, formfield_callback=_formfield
    )
    form_class.section = section
    return form_class


class MemberCreateForm(forms.ModelForm):
    """Création d'un membre par l'équipe, avec un mot de passe provisoire."""

    section = None
    password = forms.CharField(
        label="Mot de passe provisoire",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Le membre pourra le changer. 8 caractères minimum, pas trop simple.",
    )

    class Meta:
        model = User
        fields = ("username", "email", "phone", "first_name", "last_name", "role", "is_active", "is_staff")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is None or not user.is_superuser:
            self.fields.pop("is_staff", None)
        for field in self.fields.values():
            if field.label:
                field.label = str(field.label)[:1].upper() + str(field.label)[1:]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Cette adresse e-mail est déjà utilisée.")
        return email

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        if password:
            candidate = User(username=cleaned.get("username", ""), email=cleaned.get("email", ""))
            try:
                validate_password(password, candidate)
            except forms.ValidationError as error:
                self.add_error("password", error)
        return cleaned

    def save(self, commit=True):
        member = super().save(commit=False)
        member.set_password(self.cleaned_data["password"])
        if commit:
            member.save()
        return member


class PlatformSettingsForm(forms.ModelForm):
    """Paramètres économiques, regroupés par thème dans la page."""

    GROUPS = (
        ("Commission et démarrage offert", ("commission_rate", "shop_free_sales", "coach_free_visits", "facility_free_visits")),
        ("Prix des options", ("booster_price", "verified_price", "month_days")),
        ("Parrainage", ("referral_rate", "referral_cap")),
        ("Page À propos", ("about_authors", "about_story")),
    )

    class Meta:
        model = PlatformSettings
        fields = (
            "commission_rate", "shop_free_sales", "coach_free_visits", "facility_free_visits",
            "booster_price", "verified_price", "month_days", "referral_rate", "referral_cap",
            "about_authors", "about_story",
        )
        widgets = {
            "about_authors": forms.Textarea(attrs={"rows": 3, "placeholder": "Un auteur par ligne"}),
            "about_story": forms.Textarea(attrs={"rows": 6}),
        }
        help_texts = {
            "commission_rate": "Prélevée sur chaque transaction d'un pro après le démarrage offert.",
            "shop_free_sales": "Ventes sans commission pour chaque nouvelle boutique.",
            "coach_free_visits": "Visites uniques du profil avant la première commission.",
            "facility_free_visits": "Visites uniques de l'espace avant la première commission.",
            "month_days": "Durée d'un mois de Booster ou de badge Vérifié.",
            "referral_rate": "Part de la première transaction du filleul reversée au parrain.",
            "referral_cap": "Montant maximal d'une récompense.",
            "about_authors": "Un nom par ligne. Utilisé seulement tant qu'aucune fiche n'existe dans « Gestion des médias › Auteurs » (avec photo et rôle).",
            "about_story": "Un paragraphe par ligne vide.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.label = str(field.label)[:1].upper() + str(field.label)[1:]

    def groups(self):
        return [(title, [self[name] for name in names]) for title, names in self.GROUPS]


class SiteAssetForm(forms.Form):
    """
    Remplacement d'un visuel du site (une image, ou une vidéo pour la carte Booster).
    Le fichier envoyé rejoint la médiathèque ; l'ancien reste disponible dans l'historique.
    """

    file = forms.FileField(label="Nouveau fichier")
    alt = forms.CharField(label="Texte alternatif", max_length=200, required=False,
                          help_text="Décris l'image en quelques mots pour les lecteurs d'écran.")

    def __init__(self, *args, key: str, **kwargs):
        super().__init__(*args, **kwargs)
        self.key = key
        is_video = key == SiteAsset.Key.BOOSTER_VIDEO
        self.fields["file"].widget = forms.FileInput(
            attrs={"accept": "video/mp4,video/webm" if is_video else "image/jpeg,image/png,image/webp", "data-bo-file": ""}
        )
        self.fields["file"].help_text = (
            "Vidéo MP4 ou WebM, 30 Mo maximum (idéalement moins de 1 Mo)." if is_video else "Photo JPEG, PNG ou WebP, 5 Mo maximum."
        )

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if self.key == SiteAsset.Key.BOOSTER_VIDEO:
            inspect_upload(upload, "video")
            return upload
        inspect_upload(upload, "image")
        if self.key == SiteAsset.Key.LOGO:
            return upload
        return normalize_image(upload, max_width=IMAGE_MAX_WIDTH)


class ImageReplaceForm(forms.Form):
    """
    Remplacement d'une image d'un contenu depuis sa fiche (couverture, photo, bannière…).
    Fichier contrôlé (vraie signature, poids), puis réenregistré en JPEG optimisé
    (orientation corrigée, 1920 px de large au plus, métadonnées retirées).
    """

    file = forms.FileField(
        label="Nouvelle image",
        help_text="Photo JPEG, PNG ou WebP, 5 Mo maximum. Elle est optimisée pour un chargement rapide.",
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp", "data-bo-file": ""}),
    )

    def clean_file(self):
        upload = self.cleaned_data["file"]
        inspect_upload(upload, "image")
        return normalize_image(upload, max_width=IMAGE_MAX_WIDTH)


class DisplayModeForm(forms.Form):
    """Changement du mode d'affichage d'une image, en un clic."""

    mode = forms.ChoiceField(choices=DisplayMode.choices)


class DecisionForm(forms.Form):
    """Message facultatif ou obligatoire joint à une action (refus, annulation…)."""

    message = forms.CharField(label="Message", required=False, max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))


class FeaturedEventForm(forms.ModelForm):
    """
    Mise en avant d'un événement sur l'accueil : l'événement (recherché dans la liste des
    événements publiés à venir), sa priorité et sa période d'affichage, saisie par dates
    précises ou par une durée à partir du début.
    """

    section = None
    DURATIONS = (("", "Dates précises (fin ci-dessous)"), ("1", "1 jour"), ("3", "3 jours"), ("7", "1 semaine"), ("14", "2 semaines"), ("30", "1 mois"))

    duration = forms.ChoiceField(
        label="Durée d'affichage",
        choices=DURATIONS,
        required=False,
        help_text="Choisis une durée, ou laisse « Dates précises » et renseigne la fin d'affichage.",
    )

    class Meta:
        model = FeaturedEvent
        fields = ("event", "position", "starts_at", "duration", "ends_at")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        now = timezone.now()
        eligible = Q(status=SportEvent.Status.PUBLISHED, organizer__is_active=True, starts_at__gt=now)
        if self.instance.pk:
            eligible |= Q(pk=self.instance.event_id)
        event_field = self.fields["event"]
        event_field.queryset = SportEvent.objects.filter(eligible).select_related("organizer").order_by("starts_at")
        event_field.label_from_instance = lambda event: (
            f"{event.title} · {timezone.localtime(event.starts_at):%d/%m/%Y %H:%M} · {event.city} · @{event.organizer.username}"
        )
        event_field.empty_label = "Choisis un événement"
        event_field.help_text = "Événements publiés et à venir. Tape dans la recherche pour filtrer la liste."
        event_field.widget.attrs.update({"data-native": "", "data-bo-filterable": "Rechercher un événement (titre, ville, organisateur)"})
        for name in ("starts_at", "ends_at"):
            model_field = self._meta.model._meta.get_field(name)
            self.fields[name] = forms.DateTimeField(
                label=model_field.verbose_name.capitalize(),
                required=name == "starts_at",
                input_formats=[DATETIME_FORMAT, "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"],
                widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
            )
        self.fields["starts_at"].help_text = "Date et heure à partir desquelles la carte apparaît sur l'accueil."
        self.fields["ends_at"].help_text = "Date et heure auxquelles la carte quitte l'accueil (ignorée si une durée est choisie)."
        if not self.instance.pk:
            self.initial.setdefault("starts_at", timezone.localtime(now).replace(second=0, microsecond=0))
            self.initial.setdefault("duration", "7")
        for field in self.fields.values():
            if field.label:
                field.label = str(field.label)[:1].upper() + str(field.label)[1:]
        # Ordre d'affichage : la durée juste avant la fin d'affichage.
        self.order_fields(["event", "position", "starts_at", "duration", "ends_at"])

    def clean(self):
        cleaned = super().clean()
        starts_at, duration = cleaned.get("starts_at"), cleaned.get("duration")
        if starts_at and duration:
            cleaned["ends_at"] = starts_at + timedelta(days=int(duration))
            self.instance.ends_at = cleaned["ends_at"]
        if not cleaned.get("ends_at") and "ends_at" not in self.errors:
            self.add_error("ends_at", "Indique la fin d'affichage, ou choisis une durée.")
        elif starts_at and cleaned.get("ends_at") and cleaned["ends_at"] <= starts_at:
            self.add_error("ends_at", "La fin d'affichage doit suivre le début.")
        return cleaned

    def save(self, commit=True):
        feature = super().save(commit=False)
        feature.ends_at = self.cleaned_data["ends_at"]
        if not feature.pk and self.user is not None:
            feature.added_by = self.user
        if commit:
            feature.save()
        return feature
