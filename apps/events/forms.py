from django import forms
from django.db import transaction
from django.utils import timezone

from apps.core.images import normalize_image
from apps.core.validators import inspect_upload

from .models import SportEvent
from .services import taken_places

DATETIME_FORMAT = "%Y-%m-%dT%H:%M"


class EventForm(forms.ModelForm):
    starts_at = forms.DateTimeField(
        label="Début",
        input_formats=[DATETIME_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
    )
    ends_at = forms.DateTimeField(
        label="Fin (facultatif)",
        required=False,
        input_formats=[DATETIME_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
    )
    cover = forms.FileField(
        label="Photo de couverture",
        required=False,
        help_text="Facultative, format 16:10, 5 Mo maximum.",
        widget=forms.FileInput(
            attrs={
                "accept": "image/jpeg,image/png,image/webp",
                "data-crop": "16:10",
                "data-crop-width": str(SportEvent.COVER_WIDTH),
                "data-crop-preview": "#event-cover-preview",
                "data-crop-title": "Recadrer la photo de l'événement",
            }
        ),
    )
    remove_cover = forms.BooleanField(label="Retirer la photo", required=False)

    class Meta:
        model = SportEvent
        fields = ("title", "sport", "city", "venue", "starts_at", "ends_at", "capacity", "price", "description")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "ex. 10 km de la Réunification"}),
            "city": forms.TextInput(attrs={"placeholder": "ex. Yaoundé"}),
            "venue": forms.TextInput(attrs={"placeholder": "ex. Stade Ahmadou Ahidjo, entrée principale"}),
            "capacity": forms.NumberInput(attrs={"min": 1}),
            "price": forms.NumberInput(attrs={"min": 0, "step": 100}),
            "description": forms.Textarea(attrs={"rows": 6, "maxlength": 4000, "placeholder": "Programme, parcours, niveau, ce qu'il faut apporter…"}),
        }

    def clean_cover(self):
        upload = self.cleaned_data.get("cover")
        if upload:
            inspect_upload(upload, "image")
        return upload

    def clean_price(self):
        price = self.cleaned_data.get("price") or 0
        if 0 < price < SportEvent.MIN_PRICE:
            raise forms.ValidationError(f"Gratuit (0) ou {SportEvent.MIN_PRICE} XAF minimum.")
        if self.instance.pk and price != self.instance.price and self.instance.registrations.exists():
            raise forms.ValidationError("Le prix ne change plus une fois les premières inscriptions reçues.")
        return price

    def clean_capacity(self):
        capacity = self.cleaned_data.get("capacity")
        if capacity and self.instance.pk:
            taken = taken_places(self.instance)
            if capacity < taken:
                raise forms.ValidationError(f"Il y a déjà {taken} inscrit(s) : impossible de descendre en dessous.")
        return capacity

    def clean(self):
        cleaned = super().clean()
        starts_at, ends_at = cleaned.get("starts_at"), cleaned.get("ends_at")
        if starts_at and starts_at <= timezone.now() and (not self.instance.pk or starts_at != self.instance.starts_at):
            self.add_error("starts_at", "La date de début doit être dans le futur.")
        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", "La fin doit suivre le début.")
        return cleaned

    def save(self, commit=True):
        event = super().save(commit=False)
        obsolete = []
        upload = self.cleaned_data.get("cover")
        if upload:
            if event.cover and event.cover.name:
                obsolete.append((event.cover.storage, event.cover.name))
            event.cover.save("couverture.jpg", normalize_image(upload, max_width=SportEvent.COVER_WIDTH, ratio=SportEvent.COVER_RATIO), save=False)
        elif self.cleaned_data.get("remove_cover") and event.cover:
            obsolete.append((event.cover.storage, event.cover.name))
            event.cover = ""
        if commit:
            event.save()
            transaction.on_commit(lambda: [storage.delete(name) for storage, name in obsolete])
        return event


class CancelEventForm(forms.Form):
    reason = forms.CharField(label="Motif (envoyé aux inscrits)", max_length=255, required=False)
