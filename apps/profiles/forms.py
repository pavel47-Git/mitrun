from django import forms
from django.db import transaction

from apps.core.images import normalize_image
from apps.core.validators import inspect_upload

from .models import Profile

IMAGE_ACCEPT = "image/jpeg,image/png,image/webp"


class ProfileForm(forms.ModelForm):
    avatar = forms.FileField(
        label="Photo de profil",
        required=False,
        help_text="JPEG, PNG ou WebP, 5 Mo maximum. Recadrée en carré.",
        widget=forms.FileInput(
            attrs={
                "accept": IMAGE_ACCEPT,
                "data-crop": "1:1",
                "data-crop-width": str(Profile.AVATAR_WIDTH),
                "data-crop-preview": "#avatar-preview",
                "data-crop-title": "Recadrer la photo de profil",
            }
        ),
    )
    banner = forms.FileField(
        label="Bannière",
        required=False,
        help_text="Format panoramique 3:1, 5 Mo maximum.",
        widget=forms.FileInput(
            attrs={
                "accept": IMAGE_ACCEPT,
                "data-crop": "3:1",
                "data-crop-width": str(Profile.BANNER_WIDTH),
                "data-crop-preview": "#banner-preview",
                "data-crop-title": "Recadrer la bannière",
            }
        ),
    )
    remove_avatar = forms.BooleanField(label="Retirer la photo", required=False)
    remove_banner = forms.BooleanField(label="Retirer la bannière", required=False)

    class Meta:
        model = Profile
        fields = ("display_name", "bio", "city", "country", "website")
        labels = {
            "display_name": "Nom affiché",
            "bio": "Bio",
            "city": "Ville",
            "country": "Pays",
            "website": "Site web",
        }
        help_texts = {
            "display_name": "Visible sur ton profil. Ton pseudo reste inchangé.",
            "bio": "300 caractères maximum.",
        }
        widgets = {
            "display_name": forms.TextInput(attrs={"placeholder": "ex. Arsène Goudjo"}),
            "bio": forms.Textarea(attrs={"rows": 4, "maxlength": 300, "placeholder": "Ton sport, ton niveau, tes objectifs…"}),
            "city": forms.TextInput(attrs={"placeholder": "ex. Douala"}),
            "country": forms.TextInput(attrs={"placeholder": "Cameroun"}),
            "website": forms.URLInput(attrs={"placeholder": "https://"}),
        }

    def _clean_image(self, name):
        upload = self.cleaned_data.get(name)
        if upload:
            inspect_upload(upload, "image")
        return upload

    def clean_avatar(self):
        return self._clean_image("avatar")

    def clean_banner(self):
        return self._clean_image("banner")

    def clean_website(self):
        url = (self.cleaned_data.get("website") or "").strip()
        if url and not url.lower().startswith(("http://", "https://")):
            raise forms.ValidationError("L'adresse doit commencer par http:// ou https://.")
        return url

    def _replace_file(self, profile, field_name, upload, remove, *, ratio, width, obsolete):
        field = getattr(profile, field_name)
        if upload:
            if field and field.name:
                obsolete.append((field.storage, field.name))
            field.save("photo.jpg", normalize_image(upload, max_width=width, ratio=ratio), save=False)
        elif remove and field and field.name:
            obsolete.append((field.storage, field.name))
            setattr(profile, field_name, "")

    def save(self, commit=True):
        profile = super().save(commit=False)
        obsolete = []
        self._replace_file(
            profile, "avatar", self.cleaned_data.get("avatar"), self.cleaned_data.get("remove_avatar"),
            ratio=Profile.AVATAR_RATIO, width=Profile.AVATAR_WIDTH, obsolete=obsolete,
        )
        self._replace_file(
            profile, "banner", self.cleaned_data.get("banner"), self.cleaned_data.get("remove_banner"),
            ratio=Profile.BANNER_RATIO, width=Profile.BANNER_WIDTH, obsolete=obsolete,
        )
        if commit:
            profile.save()
            # Les anciens fichiers ne sont supprimés qu'une fois l'enregistrement validé.
            transaction.on_commit(lambda: [storage.delete(name) for storage, name in obsolete])
        return profile
