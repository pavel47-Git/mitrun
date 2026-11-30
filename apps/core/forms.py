from django import forms
from django.core.exceptions import ValidationError

from .constants import CITIES, SPORTS

HONEYPOT_FIELD = "company_site"


class HoneypotFormMixin:
    """
    Ajoute un champ piège invisible. Un humain ne le voit pas et le laisse
    vide ; un robot qui remplit tous les champs est refusé.
    Dans le gabarit : {% honeypot form %}.
    """

    honeypot_field_name = HONEYPOT_FIELD

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[self.honeypot_field_name] = forms.CharField(
            label="Ne pas remplir ce champ",
            required=False,
            widget=forms.TextInput(
                attrs={"autocomplete": "off", "tabindex": "-1", "class": "hp-input"}
            ),
        )

    @property
    def honeypot_field(self):
        return self[self.honeypot_field_name]

    def is_bot_submission(self) -> bool:
        return bool((self.data.get(self.add_prefix(self.honeypot_field_name)) or "").strip())

    def clean(self):
        cleaned = super().clean()
        if (cleaned.get(self.honeypot_field_name) or "").strip():
            raise ValidationError("Envoi refusé.", code="honeypot")
        return cleaned


SPORT_CHOICES = [("", "Choisir un sport")] + SPORTS

CITY_CHOICES = [("", "Choisir une ville")] + CITIES


class DesignDemoForm(HoneypotFormMixin, forms.Form):
    """Formulaire de démonstration de la page « design » (développement uniquement)."""

    name = forms.CharField(label="Nom complet", max_length=80)
    email = forms.EmailField(label="Adresse e-mail")
    sport = forms.ChoiceField(label="Sport pratiqué", choices=SPORT_CHOICES)
    city = forms.ChoiceField(label="Ville", choices=CITY_CHOICES)
    message = forms.CharField(
        label="Message",
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="500 caractères maximum.",
    )
    accept = forms.BooleanField(label="J'ai lu et j'approuve les conditions générales")


class ContactForm(HoneypotFormMixin, forms.Form):
    """Formulaire de contact (pied de page et page Contact), envoyé à l'équipe MITRUN."""

    name = forms.CharField(label="Ton nom", max_length=80, widget=forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Prénom et nom"}))
    email = forms.EmailField(label="Ton e-mail", widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "toi@exemple.com"}))
    phone = forms.CharField(label="Téléphone (facultatif)", max_length=20, required=False, widget=forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "tel", "placeholder": "6XX XX XX XX"}))
    subject = forms.CharField(label="Objet (facultatif)", max_length=120, required=False, widget=forms.TextInput(attrs={"placeholder": "Partenariat, question, signalement…"}))
    message = forms.CharField(label="Ton message", max_length=3000, widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Comment pouvons-nous t'aider ?"}))
