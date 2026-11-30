from django import forms
from django.db import transaction

from apps.accounts.models import phone_validator
from apps.core.images import normalize_image
from apps.core.validators import inspect_upload

from .models import Facility


class FacilityForm(forms.ModelForm):
    cover = forms.FileField(
        label="Photo de couverture",
        required=False,
        help_text="Format 16:10, 5 Mo maximum. Sans photo, une image par défaut est affichée.",
        widget=forms.FileInput(
            attrs={
                "accept": "image/jpeg,image/png,image/webp",
                "data-crop": "16:10",
                "data-crop-width": str(Facility.COVER_WIDTH),
                "data-crop-preview": "#cover-preview",
                "data-crop-title": "Recadrer la photo de l'espace",
            }
        ),
    )
    remove_cover = forms.BooleanField(label="Retirer la photo", required=False)

    class Meta:
        model = Facility
        fields = (
            "name", "kind", "description", "address", "city", "capacity", "equipment",
            "phone", "hourly_price", "opening_hour", "closing_hour",
        )
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "ex. Five Arena Bonamoussadi"}),
            "description": forms.Textarea(attrs={"rows": 5, "maxlength": 3000}),
            "address": forms.TextInput(attrs={"placeholder": "ex. Rue 1.234, face pharmacie du Rond-point"}),
            "city": forms.TextInput(attrs={"placeholder": "ex. Douala"}),
            "capacity": forms.NumberInput(attrs={"min": 1}),
            "equipment": forms.Textarea(attrs={"rows": 4, "placeholder": "Vestiaires\nDouches\nÉclairage de nuit\nParking"}),
            "phone": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "6XX XX XX XX"}),
            "hourly_price": forms.NumberInput(attrs={"min": 100, "step": 500}),
            "opening_hour": forms.NumberInput(attrs={"min": 0, "max": 23}),
            "closing_hour": forms.NumberInput(attrs={"min": 1, "max": 24}),
        }
        help_texts = {
            "hourly_price": "En XAF, 100 minimum. Le prix d'une réservation = prix à l'heure × durée.",
            "opening_hour": "Heure d'ouverture (0 à 23).",
            "closing_hour": "Heure de fermeture (1 à 24).",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone"].validators.append(phone_validator)

    def clean_cover(self):
        upload = self.cleaned_data.get("cover")
        if upload:
            inspect_upload(upload, "image")
        return upload

    def clean(self):
        cleaned = super().clean()
        opening, closing = cleaned.get("opening_hour"), cleaned.get("closing_hour")
        if opening is not None and closing is not None and closing <= opening:
            self.add_error("closing_hour", "L'heure de fermeture doit suivre l'heure d'ouverture.")
        return cleaned

    def save(self, commit=True):
        facility = super().save(commit=False)
        obsolete = []
        upload = self.cleaned_data.get("cover")
        if upload:
            if facility.cover and facility.cover.name:
                obsolete.append((facility.cover.storage, facility.cover.name))
            facility.cover.save(
                "cover.jpg", normalize_image(upload, max_width=Facility.COVER_WIDTH, ratio=Facility.COVER_RATIO), save=False
            )
        elif self.cleaned_data.get("remove_cover") and facility.cover:
            obsolete.append((facility.cover.storage, facility.cover.name))
            facility.cover = ""
        if commit:
            facility.save()
            transaction.on_commit(lambda: [storage.delete(name) for storage, name in obsolete])
        return facility


class BookingForm(forms.Form):
    date = forms.DateField(label="Jour", input_formats=["%Y-%m-%d"])
    start_hour = forms.IntegerField(label="Heure de début", min_value=0, max_value=23)
    hours = forms.IntegerField(label="Durée", min_value=1, max_value=6)
    note = forms.CharField(label="Message au gestionnaire", required=False, max_length=300)
