import json
import math

from django import forms
from django.core.exceptions import ValidationError

from apps.core.images import normalize_image
from apps.core.media import video_duration
from apps.core.validators import inspect_upload

from .models import Post, PostMedia, Story
from .services import link_choices

MEDIA_TYPES = "image/jpeg,image/png,image/webp,image/gif,video/mp4,video/quicktime,video/webm"
POST_PHOTO_WIDTH = 1600
STORY_PHOTO_WIDTH = 1080
VIDEO_EXTENSIONS = {"mp4": ".mp4", "quicktime": ".mov", "webm": ".webm"}

# Textes et emojis posés sur une story (éditeur de static/js/modules/story-editor.js).
OVERLAY_MAX = 12
OVERLAY_TEXT_MAX = 120
OVERLAY_EMOJI_MAX = 16
OVERLAY_COLORS = ("#ffffff", "#0a0d06", "#b8ff4f", "#ffd34d", "#ff7a45", "#5ee7ff", "#ff5fa2")
OVERLAY_FONTS = ("classique", "titre", "etroit", "italique")
OVERLAY_STYLES = ("simple", "fond")


def _unit(value, low: float, high: float, default: float) -> float:
    """Nombre borné (positions et tailles relatives à l'écran de la story)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(number) or math.isinf(number):
        return default
    return round(min(high, max(low, number)), 4)


def clean_overlay(item) -> dict | None:
    """Un texte ou un emoji posé sur la story, réduit aux seules valeurs autorisées."""
    if not isinstance(item, dict) or item.get("type") not in ("text", "emoji"):
        return None
    kind = item["type"]
    text = str(item.get("text") or "").strip()[: OVERLAY_TEXT_MAX if kind == "text" else OVERLAY_EMOJI_MAX]
    if not text:
        return None
    overlay = {
        "type": kind,
        "text": text,
        "x": _unit(item.get("x"), 0, 1, 0.5),
        "y": _unit(item.get("y"), 0, 1, 0.5),
        "size": _unit(item.get("size"), 0.03, 0.5, 0.08 if kind == "text" else 0.16),
    }
    if kind == "text":
        overlay["color"] = item.get("color") if item.get("color") in OVERLAY_COLORS else OVERLAY_COLORS[0]
        overlay["font"] = item.get("font") if item.get("font") in OVERLAY_FONTS else OVERLAY_FONTS[0]
        overlay["style"] = item.get("style") if item.get("style") in OVERLAY_STYLES else OVERLAY_STYLES[0]
    return overlay


class MultipleMediaInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleMediaField(forms.FileField):
    widget = MultipleMediaInput

    def clean(self, data, initial=None):
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        return [super(MultipleMediaField, self).clean(item, initial) for item in files]


def prepare_media(upload, photo_width: int):
    """Contrôle un fichier envoyé ; renvoie (fichier prêt à enregistrer, « image » ou « video », format)."""
    kind, fmt = inspect_upload(upload, ("image", "video"))
    if kind == "image":
        return normalize_image(upload, max_width=photo_width), PostMedia.Kind.IMAGE, fmt
    upload.name = f"video{VIDEO_EXTENSIONS[fmt]}"
    return upload, PostMedia.Kind.VIDEO, fmt


class PostForm(forms.Form):
    text = forms.CharField(
        label="Ton message",
        required=False,
        max_length=Post.TEXT_MAX,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Un entraînement, un résultat, une annonce…", "data-autogrow": ""}),
    )
    kind = forms.ChoiceField(label="Type de publication", choices=Post.Kind.choices, initial=Post.Kind.NEWS, widget=forms.RadioSelect)
    link = forms.ChoiceField(label="Ce que tu proposes", required=False)
    media = MultipleMediaField(
        label="Photos et vidéos",
        required=False,
        help_text=f"Jusqu'à {Post.MAX_MEDIA} fichiers : photos (5 Mo) ou vidéos MP4, MOV, WebM (30 Mo).",
        widget=MultipleMediaInput(attrs={"accept": MEDIA_TYPES, "data-composer-input": ""}),
    )

    def __init__(self, *args, user, editing: Post | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.editing = editing
        self.groups = link_choices(user)
        self.fields["link"].choices = [("", "Choisis ce que tu mets en avant")] + self.groups
        if not self.groups:
            self.fields["kind"].choices = [(Post.Kind.NEWS, Post.Kind.NEWS.label)]
        if editing is not None:
            del self.fields["media"]

    @property
    def can_offer(self) -> bool:
        return bool(self.groups)

    def clean_media(self):
        uploads = self.cleaned_data.get("media") or []
        if len(uploads) > Post.MAX_MEDIA:
            raise ValidationError(f"{Post.MAX_MEDIA} photos ou vidéos au maximum.")
        prepared = []
        for upload in uploads:
            stored, kind, _ = prepare_media(upload, POST_PHOTO_WIDTH)
            prepared.append((stored, kind))
        return prepared

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get("kind")
        if kind == Post.Kind.OFFER and not cleaned.get("link"):
            self.add_error("link", "Choisis le produit, l'espace ou le forfait à mettre en avant.")
        has_media = bool(cleaned.get("media")) or (self.editing is not None and self.editing.media.exists())
        if not (cleaned.get("text") or "").strip() and not has_media and not (self.editing and self.editing.is_share):
            raise ValidationError("Écris un texte ou ajoute une photo ou une vidéo.")
        return cleaned


class CommentForm(forms.Form):
    text = forms.CharField(
        label="Ton commentaire",
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 1, "placeholder": "Écrire un commentaire…", "data-autogrow": ""}),
        error_messages={"required": "Ton commentaire est vide."},
    )
    reply_to = forms.IntegerField(required=False, widget=forms.HiddenInput)


class ShareForm(forms.Form):
    text = forms.CharField(
        label="Ajouter un mot (facultatif)",
        required=False,
        max_length=Post.TEXT_MAX,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Pourquoi tu partages ?"}),
    )


class StoryForm(forms.Form):
    kind = forms.ChoiceField(label="Type de story", choices=Story.Kind.choices, initial=Story.Kind.PHOTO, widget=forms.RadioSelect)
    media = forms.FileField(
        label="Photo ou vidéo",
        required=False,
        help_text="Photo (5 Mo) ou vidéo de 30 secondes au maximum (30 Mo).",
        widget=forms.FileInput(attrs={"accept": MEDIA_TYPES, "data-story-input": ""}),
    )
    text = forms.CharField(
        label="Texte",
        required=False,
        max_length=Story.TEXT_MAX,
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": Story.TEXT_MAX, "placeholder": "Écris ton message…", "data-story-text": ""}),
    )
    background = forms.ChoiceField(label="Fond", choices=Story.Background.choices, initial=Story.Background.GREEN, widget=forms.RadioSelect)
    overlays = forms.CharField(required=False, max_length=8000, widget=forms.HiddenInput)

    def clean_overlays(self):
        raw = (self.cleaned_data.get("overlays") or "").strip()
        if not raw:
            return []
        try:
            items = json.loads(raw)
        except ValueError:
            raise ValidationError("Les textes posés sur la story sont illisibles. Réessaie.") from None
        if not isinstance(items, list):
            raise ValidationError("Les textes posés sur la story sont illisibles. Réessaie.")
        if len(items) > OVERLAY_MAX:
            raise ValidationError(f"{OVERLAY_MAX} textes ou emojis au maximum sur une story.")
        return [overlay for overlay in map(clean_overlay, items) if overlay]

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get("kind")
        upload = cleaned.get("media")
        cleaned["duration"] = None
        overlays = cleaned.get("overlays") or []
        if not (cleaned.get("text") or "").strip() and overlays:
            # Texte lisible de la story (modération, lecteurs d'écran) : ce qui est écrit dessus.
            cleaned["text"] = " ".join(item["text"] for item in overlays)[: Story.TEXT_MAX]
        if kind == Story.Kind.TEXT:
            cleaned["media"] = None
            if not (cleaned.get("text") or "").strip():
                self.add_error("text", "Écris le texte de ta story.")
            return cleaned
        if not upload:
            self.add_error("media", "Ajoute une photo ou une vidéo.")
            return cleaned
        try:
            stored, media_kind, fmt = prepare_media(upload, STORY_PHOTO_WIDTH)
        except ValidationError as error:
            self.add_error("media", error)
            return cleaned
        if media_kind == PostMedia.Kind.VIDEO:
            duration = video_duration(upload, fmt)
            if duration is None:
                self.add_error("media", "Impossible de lire la durée de cette vidéo. Envoie-la au format MP4 ou MOV.")
                return cleaned
            if duration > Story.MAX_VIDEO_SECONDS + 0.5:
                self.add_error("media", f"Vidéo trop longue ({duration:.0f} s) : 30 secondes au maximum.")
                return cleaned
            cleaned["kind"] = Story.Kind.VIDEO
            cleaned["duration"] = duration
        else:
            cleaned["kind"] = Story.Kind.PHOTO
        cleaned["media"] = stored
        return cleaned
