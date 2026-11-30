from django import forms
from django.core.exceptions import ValidationError

from apps.core.phone import normalize_cm_mobile

from .models import Payment

METHOD_DETAILS = {
    Payment.Method.MTN: ("MTN Mobile Money", "Validation sur ton téléphone MTN", "mtn"),
    Payment.Method.ORANGE: ("Orange Money", "Validation sur ton téléphone Orange", "orange"),
    Payment.Method.CARD: ("Carte bancaire", "Visa, Mastercard (simulation)", "card"),
}


class MethodForm(forms.Form):
    method = forms.ChoiceField(
        label="Moyen de paiement",
        choices=Payment.Method.choices,
        widget=forms.RadioSelect,
        error_messages={"required": "Choisissez un moyen de paiement."},
    )
    phone = forms.CharField(
        label="Numéro Mobile Money",
        required=False,
        max_length=20,
        widget=forms.TextInput(attrs={"inputmode": "tel", "placeholder": "6XX XX XX XX", "autocomplete": "tel"}),
        help_text="9 chiffres commençant par 6.",
    )

    def method_cards(self):
        current = self.data.get(self.add_prefix("method")) or self.initial.get("method") or ""
        return [
            {
                "value": value,
                "title": METHOD_DETAILS[value][0],
                "text": METHOD_DETAILS[value][1],
                "tone": METHOD_DETAILS[value][2],
                "checked": current == value,
                "id": f"id_method_{value}",
            }
            for value in Payment.Method.values
        ]

    def clean(self):
        cleaned = super().clean()
        method = cleaned.get("method")
        if method in (Payment.Method.MTN, Payment.Method.ORANGE):
            try:
                cleaned["phone"] = normalize_cm_mobile(cleaned.get("phone", ""))
            except ValidationError as error:
                self.add_error("phone", error)
        else:
            cleaned["phone"] = ""
        return cleaned
