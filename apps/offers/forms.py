from django import forms
from django.db import transaction

from apps.core.images import normalize_image
from apps.core.validators import inspect_upload
from apps.facilities.models import Facility
from apps.professional_profiles.services import validated_activities

from .models import Offer

# Types d'offres autorisés selon l'activité (tableau du cahier des charges, 6.4).
KINDS_BY_ACTIVITY = {
    Offer.Activity.COACH: (Offer.Kind.SESSION_PACK, Offer.Kind.MONTHLY),
    Offer.Activity.FACILITY_MANAGER: (Offer.Kind.MONTHLY, Offer.Kind.PACKAGE),
}


def offer_activities(user) -> list[str]:
    return [activity for activity in KINDS_BY_ACTIVITY if activity in validated_activities(user)]


class OfferForm(forms.ModelForm):
    photo = forms.FileField(
        label="Photo",
        required=False,
        help_text="Facultative, format 16:10. Sans photo, une image par défaut est affichée.",
        widget=forms.FileInput(
            attrs={
                "accept": "image/jpeg,image/png,image/webp",
                "data-crop": "16:10",
                "data-crop-width": str(Offer.PHOTO_WIDTH),
                "data-crop-preview": "#offer-photo-preview",
                "data-crop-title": "Recadrer la photo de l'offre",
            }
        ),
    )
    remove_photo = forms.BooleanField(label="Retirer la photo", required=False)

    class Meta:
        model = Offer
        fields = ("activity", "kind", "facility", "title", "description", "price", "sessions", "validity_days", "with_coach")
        labels = {"with_coach": "Séances encadrées par un coach"}
        help_texts = {
            "price": "En XAF, 100 minimum.",
            "sessions": "Pour un forfait ou un package.",
            "validity_days": "30 jours pour un abonnement mensuel classique.",
        }
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "ex. 10 séances de préparation physique"}),
            "description": forms.Textarea(attrs={"rows": 5, "maxlength": 2000}),
            "price": forms.NumberInput(attrs={"min": 100, "step": 500}),
            "sessions": forms.NumberInput(attrs={"min": 1}),
            "validity_days": forms.NumberInput(attrs={"min": 1, "max": 366}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        activities = offer_activities(user)
        self.fields["activity"].choices = [(value, label) for value, label in Offer.Activity.choices if value in activities]
        if len(activities) == 1 and not self.instance.pk:
            self.initial.setdefault("activity", activities[0])
        self.fields["facility"].queryset = Facility.objects.filter(manager=user)
        self.fields["facility"].required = False
        self.fields["facility"].empty_label = "Choisir un de mes espaces"

    def clean_photo(self):
        upload = self.cleaned_data.get("photo")
        if upload:
            inspect_upload(upload, "image")
        return upload

    def clean(self):
        cleaned = super().clean()
        activity, kind = cleaned.get("activity"), cleaned.get("kind")
        if not activity or not kind:
            return cleaned
        if kind not in KINDS_BY_ACTIVITY[activity]:
            allowed = ", ".join(Offer.Kind(value).label.lower() for value in KINDS_BY_ACTIVITY[activity])
            self.add_error("kind", f"En tant que {Offer.Activity(activity).label.lower()}, tu peux proposer : {allowed}.")
        if kind in (Offer.Kind.SESSION_PACK, Offer.Kind.PACKAGE) and not cleaned.get("sessions"):
            self.add_error("sessions", "Indique le nombre de séances.")
        if kind == Offer.Kind.MONTHLY:
            cleaned["sessions"] = None
        if kind != Offer.Kind.PACKAGE:
            cleaned["with_coach"] = False
        if activity == Offer.Activity.FACILITY_MANAGER:
            if not cleaned.get("facility"):
                self.add_error("facility", "Choisis l'espace concerné par l'offre.")
        else:
            cleaned["facility"] = None
        return cleaned

    def save(self, commit=True):
        offer = super().save(commit=False)
        offer.owner = self.user
        obsolete = []
        upload = self.cleaned_data.get("photo")
        if upload:
            if offer.photo and offer.photo.name:
                obsolete.append((offer.photo.storage, offer.photo.name))
            offer.photo.save("offre.jpg", normalize_image(upload, max_width=Offer.PHOTO_WIDTH, ratio=Offer.PHOTO_RATIO), save=False)
        elif self.cleaned_data.get("remove_photo") and offer.photo:
            obsolete.append((offer.photo.storage, offer.photo.name))
            offer.photo = ""
        if commit:
            offer.save()
            transaction.on_commit(lambda: [storage.delete(name) for storage, name in obsolete])
        return offer
