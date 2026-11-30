from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils import timezone

from apps.accounts.models import phone_validator
from apps.core.constants import SPORTS

from .models import PROFILE_MODELS, Activity, ProfessionalApplication

MAX_LINKS = 5

# Champs obligatoires selon l'activité (cahier des charges, 5.2).
REQUIRED_FIELDS = {
    Activity.COACH: ("discipline", "experience_years", "zone", "city", "description"),
    Activity.FACILITY_MANAGER: ("structure_name", "city", "description"),
    Activity.SELLER: ("structure_name", "city", "description"),
    Activity.ORGANIZER: ("structure_name", "city", "description"),
}

# Champs propres au coach : vidés pour les autres activités (pas de discipline pour un vendeur).
COACH_ONLY = ("discipline", "experience_years", "zone", "hourly_rate")

STRUCTURE_LABELS = {
    Activity.FACILITY_MANAGER: "Nom de la structure",
    Activity.SELLER: "Nom de la boutique",
    Activity.ORGANIZER: "Nom de l'organisation",
}

ACTIVITY_DETAILS = {
    Activity.COACH: ("stopwatch", "Coach", "Forfaits de séances, abonnements de coaching, avis."),
    Activity.FACILITY_MANAGER: ("pitch", "Gestionnaire d'espace", "Terrains, salles, piscines et courts à réserver."),
    Activity.SELLER: ("store", "Vendeur", "Une boutique, des produits, des commandes."),
    Activity.ORGANIZER: ("trophy", "Organisateur", "Tournois, courses, stages et inscriptions."),
}


class ProApplicationForm(forms.ModelForm):
    activity = forms.ChoiceField(
        label="Activité",
        choices=Activity.choices,
        widget=forms.RadioSelect,
        error_messages={"required": "Choisissez une activité."},
    )
    discipline = forms.ChoiceField(
        label="Discipline", required=False, choices=[("", "Choisir une discipline")] + SPORTS
    )
    accept_pro_terms = forms.BooleanField(
        label="J'ai lu et j'approuve les conditions professionnelles (commission de 5 %)",
        error_messages={"required": "Vous devez approuver les conditions professionnelles."},
    )

    class Meta:
        model = ProfessionalApplication
        fields = (
            "activity",
            "discipline",
            "experience_years",
            "zone",
            "hourly_rate",
            "structure_name",
            "city",
            "phone",
            "description",
            "useful_links",
        )
        labels = {
            "experience_years": "Années d'expérience",
            "zone": "Zone d'intervention",
            "hourly_rate": "Tarif horaire (XAF)",
            "structure_name": "Nom de la structure",
            "city": "Ville",
            "phone": "Téléphone professionnel",
            "description": "Présentation",
            "useful_links": "Liens utiles",
        }
        help_texts = {
            "hourly_rate": "Facultatif. 100 XAF minimum.",
            "phone": "Facultatif. Il n'est pas affiché publiquement.",
            "description": "Ton parcours, tes diplômes, ce que tu proposes (1 500 caractères maximum).",
            "useful_links": "Facultatif. Un lien par ligne (réseaux sociaux, site, vidéos), 5 au maximum.",
        }
        widgets = {
            "experience_years": forms.NumberInput(attrs={"min": 0, "max": 60, "placeholder": "ex. 5"}),
            "zone": forms.TextInput(attrs={"placeholder": "ex. Bonapriso, Akwa, à domicile"}),
            "hourly_rate": forms.NumberInput(attrs={"min": 100, "step": 100, "placeholder": "ex. 5000"}),
            "structure_name": forms.TextInput(attrs={"placeholder": "ex. Complexe sportif de Bonamoussadi"}),
            "city": forms.TextInput(attrs={"placeholder": "ex. Douala"}),
            "phone": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "6XX XX XX XX"}),
            "description": forms.Textarea(attrs={"rows": 5, "maxlength": 1500}),
            "useful_links": forms.Textarea(attrs={"rows": 3, "placeholder": "https://instagram.com/…"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields["phone"].validators.append(phone_validator)

    def activity_cards(self):
        """Cartes de choix de l'activité, avec icône et description."""
        current = self.data.get(self.add_prefix("activity")) or self.initial.get("activity") or ""
        cards = []
        for value, label in Activity.choices:
            icon, title, text = ACTIVITY_DETAILS[value]
            cards.append(
                {
                    "value": value,
                    "title": title,
                    "text": text,
                    "icon": icon,
                    "checked": current == value,
                    "structure_label": STRUCTURE_LABELS.get(value, ""),
                    "id": f"{self.auto_id % 'activity'}_{value}",
                }
            )
        return cards

    def clean_useful_links(self):
        lines = [line.strip() for line in (self.cleaned_data.get("useful_links") or "").splitlines() if line.strip()]
        if len(lines) > MAX_LINKS:
            raise ValidationError(f"{MAX_LINKS} liens au maximum.")
        validate = URLValidator(schemes=["http", "https"])
        for line in lines:
            try:
                validate(line)
            except ValidationError as exc:
                raise ValidationError(f"Lien invalide : {line[:60]}") from exc
        return "\n".join(lines)

    def clean_phone(self):
        return " ".join((self.cleaned_data.get("phone") or "").split())

    def clean(self):
        cleaned = super().clean()
        activity = cleaned.get("activity")
        if not activity:
            return cleaned

        for name in REQUIRED_FIELDS[activity]:
            value = cleaned.get(name)
            if value in (None, ""):
                self.add_error(name, "Ce champ est obligatoire pour cette activité.")
        if activity != Activity.COACH:
            for name in COACH_ONLY:
                cleaned[name] = None if name in ("experience_years", "hourly_rate") else ""
        else:
            cleaned["structure_name"] = ""

        if self.user is not None:
            if PROFILE_MODELS[activity].objects.filter(user=self.user).exists():
                raise ValidationError("Cette activité est déjà validée sur ton compte.")
            if ProfessionalApplication.objects.filter(
                user=self.user, activity=activity, status=ProfessionalApplication.Status.PENDING
            ).exists():
                raise ValidationError("Une demande pour cette activité est déjà en cours d'examen.")
        return cleaned

    def save(self, commit=True):
        # Les champs hors activité ont déjà été vidés dans clean().
        application = super().save(commit=False)
        application.user = self.user
        application.accepted_pro_terms_at = timezone.now()
        application.pro_terms_version = settings.MITRUN_PRO_TERMS_VERSION
        if commit:
            application.save()
        return application


class DecisionForm(forms.Form):
    decision = forms.ChoiceField(choices=[("approve", "Accepter"), ("reject", "Refuser")])
    message = forms.CharField(
        label="Message au membre",
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Obligatoire en cas de refus."}),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("decision") == "reject" and not (cleaned.get("message") or "").strip():
            self.add_error("message", "Indiquez le motif du refus : il sera envoyé au membre.")
        return cleaned
