from django import forms
from django.db import transaction

from apps.accounts.models import phone_validator
from apps.core.images import normalize_image
from apps.core.validators import inspect_upload

from .models import Category, Order, Product, ProductImage, Shop

IMAGE_TYPES = "image/jpeg,image/png,image/webp"


class ShopForm(forms.ModelForm):
    class Meta:
        model = Shop
        fields = ("name", "city", "phone", "description", "is_active")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "ex. Douala Running Store"}),
            "city": forms.TextInput(attrs={"placeholder": "ex. Douala"}),
            "phone": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "6XX XX XX XX"}),
            "description": forms.Textarea(attrs={"rows": 4, "maxlength": 2000, "placeholder": "Ce que tu vends, tes délais de livraison, tes conditions…"}),
        }
        help_texts = {
            "is_active": "Une boutique fermée disparaît du catalogue ; ses commandes en cours restent à traiter.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone"].validators.append(phone_validator)


class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    widget = MultipleImageInput

    def clean(self, data, initial=None):
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        return [super(MultipleImageField, self).clean(item, initial) for item in files]


class ProductForm(forms.ModelForm):
    photo = forms.FileField(
        label="Photo principale",
        required=False,
        help_text="Obligatoire, recadrée au carré (1:1), 5 Mo maximum.",
        widget=forms.FileInput(
            attrs={
                "accept": IMAGE_TYPES,
                "data-crop": "1:1",
                "data-crop-width": str(Product.PHOTO_WIDTH),
                "data-crop-preview": "#product-photo-preview",
                "data-crop-title": "Recadrer la photo principale",
            }
        ),
    )
    extra_photos = MultipleImageField(
        label="Photos supplémentaires",
        required=False,
        help_text=f"Jusqu'à {Product.MAX_EXTRA_PHOTOS} photos, recadrées au carré automatiquement.",
        widget=MultipleImageInput(attrs={"accept": IMAGE_TYPES, "data-extra-photos": ""}),
    )
    remove_images = forms.ModelMultipleChoiceField(
        label="Photos à retirer", queryset=ProductImage.objects.none(), required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = Product
        fields = ("name", "category", "category_other", "condition", "description", "price", "stock", "is_visible")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "ex. Chaussures de running Kalenji taille 42"}),
            "category_other": forms.TextInput(attrs={"placeholder": "ex. Matériel de pétanque"}),
            "description": forms.Textarea(attrs={"rows": 5, "maxlength": 4000}),
            "price": forms.NumberInput(attrs={"min": Product.MIN_PRICE, "step": 100}),
            "stock": forms.NumberInput(attrs={"min": 0}),
        }
        help_texts = {
            "price": f"En XAF, {Product.MIN_PRICE} minimum.",
            "stock": "À 0, le produit s'affiche « Rupture de stock » et ne peut plus être acheté.",
            "category_other": "Obligatoire avec la catégorie « Autre ».",
            "is_visible": "Décoche pour masquer le produit sans le supprimer.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.all()
        self.fields["category"].empty_label = "Choisis une catégorie"
        self.fields["condition"].choices = [("", "Choisis l'état")] + list(Product.Condition.choices)
        other = Category.objects.filter(is_other=True).values_list("pk", flat=True).first()
        self.fields["category"].widget.attrs["data-other-category"] = str(other or "")
        if self.instance.pk:
            self.fields["remove_images"].queryset = self.instance.images.all()

    def clean_photo(self):
        upload = self.cleaned_data.get("photo")
        if upload:
            inspect_upload(upload, "image")
        elif not (self.instance.pk and self.instance.photo):
            raise forms.ValidationError("La photo principale est obligatoire.")
        return upload

    def clean_extra_photos(self):
        uploads = self.cleaned_data.get("extra_photos") or []
        for upload in uploads:
            inspect_upload(upload, "image")
        return uploads

    def clean(self):
        cleaned = super().clean()
        category = cleaned.get("category")
        if category is not None:
            if category.is_other:
                if not (cleaned.get("category_other") or "").strip():
                    self.add_error("category_other", "Précise la catégorie quand tu choisis « Autre ».")
            else:
                cleaned["category_other"] = ""
        kept = 0
        if self.instance.pk:
            removed = {image.pk for image in cleaned.get("remove_images") or []}
            kept = self.instance.images.exclude(pk__in=removed).count()
        if kept + len(cleaned.get("extra_photos") or []) > Product.MAX_EXTRA_PHOTOS:
            self.add_error(
                "extra_photos",
                f"{Product.MAX_EXTRA_PHOTOS} photos supplémentaires au maximum (tu en as déjà {kept}).",
            )
        return cleaned

    def save(self, commit=True):
        product = super().save(commit=False)
        obsolete = []
        upload = self.cleaned_data.get("photo")
        if upload:
            if product.photo and product.photo.name:
                obsolete.append((product.photo.storage, product.photo.name))
            product.photo.save("produit.jpg", normalize_image(upload, max_width=Product.PHOTO_WIDTH, ratio=1.0), save=False)
        if commit:
            with transaction.atomic():
                product.save()
                self._save_images(product, obsolete)
            transaction.on_commit(lambda: [storage.delete(name) for storage, name in obsolete])
        return product

    def _save_images(self, product, obsolete):
        for image in self.cleaned_data.get("remove_images") or []:
            obsolete.append((image.image.storage, image.image.name))
            image.delete()
        position = (product.images.order_by("-position").values_list("position", flat=True).first() or 0) + 1
        for offset, upload in enumerate(self.cleaned_data.get("extra_photos") or []):
            image = ProductImage(product=product, position=position + offset)
            image.image.save("photo.jpg", normalize_image(upload, max_width=Product.PHOTO_WIDTH, ratio=1.0), save=False)
            image.save()


class CheckoutForm(forms.Form):
    address = forms.CharField(
        label="Adresse de livraison", max_length=255,
        widget=forms.TextInput(attrs={"placeholder": "Quartier, rue, point de repère", "autocomplete": "street-address"}),
    )
    city = forms.CharField(label="Ville", max_length=80, widget=forms.TextInput(attrs={"placeholder": "ex. Yaoundé", "autocomplete": "address-level2"}))
    phone = forms.CharField(
        label="Téléphone", max_length=20, validators=[phone_validator],
        widget=forms.TextInput(attrs={"inputmode": "tel", "placeholder": "6XX XX XX XX", "autocomplete": "tel"}),
        help_text="Le vendeur t'appelle pour organiser la livraison.",
    )
    note = forms.CharField(
        label="Note au vendeur", required=False, max_length=500,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Taille, couleur, horaires de livraison… (facultatif)"}),
    )


class ShipForm(forms.Form):
    tracking_note = forms.CharField(
        label="Informations d'expédition", required=False, max_length=255,
        widget=forms.TextInput(attrs={"placeholder": "ex. Remis à l'agence Touristique Express, colis n° 4521"}),
    )


class CancelForm(forms.Form):
    reason = forms.CharField(label="Motif", required=False, max_length=255, widget=forms.TextInput(attrs={"placeholder": "ex. Article endommagé, plus disponible…"}))


ORDER_FILTERS = (
    ("", "Toutes"),
    (Order.Status.PAID, "À préparer"),
    (Order.Status.SHIPPED, "Expédiées"),
    (Order.Status.DELIVERED, "Livrées"),
    ("closed", "Annulées"),
)
