import os

from django import forms
from django.core.exceptions import ValidationError

from apps.core.images import normalize_image
from apps.core.media import video_duration
from apps.core.validators import MB, inspect_upload

from .models import VOICE_MAX_SECONDS, Message

ATTACHMENT_ACCEPT = "image/jpeg,image/png,image/webp,image/gif,video/mp4,video/quicktime,video/webm,application/pdf"
VOICE_MAX_BYTES = 3 * MB  # 2 minutes d'Opus ou d'AAC tiennent largement dans 3 Mo
EXTENSIONS = {"mp4": ".mp4", "quicktime": ".mov", "webm": ".webm", "ogg": ".ogg", "m4a": ".m4a", "mp3": ".mp3", "wav": ".wav", "pdf": ".pdf"}


class MessageForm(forms.Form):
    text = forms.CharField(required=False, max_length=Message.TEXT_MAX)
    file = forms.FileField(required=False)
    voice = forms.FileField(required=False)
    duration = forms.IntegerField(required=False, min_value=0, max_value=VOICE_MAX_SECONDS + 5)
    reply_to = forms.IntegerField(required=False)

    def clean(self):
        cleaned = super().clean()
        upload, voice = cleaned.get("file"), cleaned.get("voice")
        cleaned.update({"kind": Message.Kind.TEXT, "upload": None, "attachment_name": "", "attachment_size": 0})
        if voice:
            try:
                _, fmt = inspect_upload(voice, "audio", max_bytes=VOICE_MAX_BYTES)
            except ValidationError as error:
                raise ValidationError(f"Message vocal refusé : {error.messages[0]}") from error
            measured = video_duration(voice, fmt) if fmt in ("mp4", "m4a", "webm") else None
            if measured is not None and measured > VOICE_MAX_SECONDS + 1:
                raise ValidationError("Un message vocal dure 2 minutes au maximum.")
            seconds = round(measured) if measured is not None else cleaned.get("duration")
            voice.name = f"vocal{EXTENSIONS.get(fmt, '.webm')}"
            cleaned.update(
                kind=Message.Kind.VOICE, upload=voice, attachment_name="Message vocal", attachment_size=voice.size,
                duration=min(int(seconds or 0), VOICE_MAX_SECONDS) or None,
            )
        elif upload:
            original = os.path.basename(upload.name or "fichier")[:150]
            kind, fmt = inspect_upload(upload, ("image", "video", "pdf"))
            if kind == "image":
                stored = normalize_image(upload, max_width=1600)
                cleaned.update(kind=Message.Kind.IMAGE, upload=stored, attachment_name=original, attachment_size=stored.size)
            else:
                upload.name = f"piece{EXTENSIONS[fmt]}"
                cleaned.update(
                    kind=Message.Kind.VIDEO if kind == "video" else Message.Kind.PDF,
                    upload=upload, attachment_name=original, attachment_size=upload.size,
                )
        elif not (cleaned.get("text") or "").strip():
            raise ValidationError("Ton message est vide.")
        return cleaned


class EditForm(forms.Form):
    text = forms.CharField(max_length=Message.TEXT_MAX, error_messages={"required": "Le message ne peut pas être vide."})
