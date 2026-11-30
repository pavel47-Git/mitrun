from django import forms
from django.core.exceptions import ValidationError

from apps.core.phone import normalize_cm_mobile

from .models import ReferralReward


class PayoutForm(forms.Form):
    method = forms.ChoiceField(
        label="Recevoir sur",
        choices=ReferralReward.PayoutMethod.choices,
        widget=forms.RadioSelect,
        error_messages={"required": "Choisissez MTN Mobile Money ou Orange Money."},
    )
    phone = forms.CharField(
        label="Numéro Mobile Money",
        max_length=20,
        help_text="Numéro camerounais : 9 chiffres commençant par 6.",
        widget=forms.TextInput(attrs={"inputmode": "tel", "placeholder": "6XX XX XX XX", "autocomplete": "tel"}),
    )

    def clean_phone(self):
        try:
            return normalize_cm_mobile(self.cleaned_data.get("phone", ""))
        except ValidationError as error:
            raise ValidationError(error.messages[0]) from error


class ReceiptLookupForm(forms.Form):
    number = forms.CharField(
        label="Numéro du reçu",
        max_length=20,
        widget=forms.TextInput(attrs={"placeholder": "MIT-2026-000123", "autocapitalize": "characters"}),
    )
    code = forms.CharField(
        label="Code de vérification",
        max_length=8,
        min_length=8,
        help_text="Les 8 caractères imprimés sous le QR code.",
        widget=forms.TextInput(attrs={"placeholder": "ex. 3F2A9C0B", "autocapitalize": "characters"}),
    )

    def clean_number(self):
        return self.cleaned_data["number"].strip().upper()

    def clean_code(self):
        return self.cleaned_data["code"].strip().lower()


class VerificationDecisionForm(forms.Form):
    decision = forms.ChoiceField(choices=[("approve", "Accorder"), ("reject", "Refuser et rembourser")])
    message = forms.CharField(required=False, max_length=1000)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "reject" and not (cleaned.get("message") or "").strip():
            self.add_error("message", "Indiquez le motif du refus : il sera envoyé au pro.")
        return cleaned
