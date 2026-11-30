from django import forms

from apps.core.images import normalize_image
from apps.core.validators import inspect_upload

from .models import Community

IMAGE_ACCEPT = "image/jpeg,image/png,image/webp"


class CommunityForm(forms.ModelForm):
    photo = forms.FileField(
        label="Photo",
        required=False,
        help_text="Obligatoire, recadrée en carré, 5 Mo maximum.",
        widget=forms.FileInput(
            attrs={
                "accept": IMAGE_ACCEPT,
                "data-crop": "1:1",
                "data-crop-width": str(Community.PHOTO_WIDTH),
                "data-crop-preview": "#community-photo-preview",
                "data-crop-title": "Recadrer la photo de la communauté",
            }
        ),
    )
    banner = forms.FileField(
        label="Bannière",
        required=False,
        help_text="Facultative, format panoramique 3:1.",
        widget=forms.FileInput(
            attrs={
                "accept": IMAGE_ACCEPT,
                "data-crop": "3:1",
                "data-crop-width": str(Community.BANNER_WIDTH),
                "data-crop-preview": "#community-banner-preview",
                "data-crop-title": "Recadrer la bannière",
            }
        ),
    )
    remove_banner = forms.BooleanField(label="Retirer la bannière", required=False)

    class Meta:
        model = Community
        fields = ("name", "sport", "visibility", "description")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "ex. Runners de Bonamoussadi"}),
            "description": forms.Textarea(attrs={"rows": 5, "maxlength": 2000, "placeholder": "Qui vous êtes, quand vous vous retrouvez, le niveau attendu…"}),
            "visibility": forms.RadioSelect,
        }

    def clean_photo(self):
        upload = self.cleaned_data.get("photo")
        if upload:
            inspect_upload(upload, "image")
        elif not (self.instance.pk and self.instance.photo):
            raise forms.ValidationError("La photo de la communauté est obligatoire.")
        return upload

    def clean_banner(self):
        upload = self.cleaned_data.get("banner")
        if upload:
            inspect_upload(upload, "image")
        return upload

    def apply_images(self, community: Community) -> list:
        """Enregistre les images sur l'instance (avant save) ; renvoie les anciens fichiers à supprimer."""
        obsolete = []
        photo = self.cleaned_data.get("photo")
        if photo:
            if community.photo and community.photo.name:
                obsolete.append((community.photo.storage, community.photo.name))
            community.photo.save("photo.jpg", normalize_image(photo, max_width=Community.PHOTO_WIDTH, ratio=1.0), save=False)
        banner = self.cleaned_data.get("banner")
        if banner:
            if community.banner and community.banner.name:
                obsolete.append((community.banner.storage, community.banner.name))
            community.banner.save("banniere.jpg", normalize_image(banner, max_width=Community.BANNER_WIDTH, ratio=3.0), save=False)
        elif self.cleaned_data.get("remove_banner") and community.banner:
            obsolete.append((community.banner.storage, community.banner.name))
            community.banner = ""
        return obsolete
