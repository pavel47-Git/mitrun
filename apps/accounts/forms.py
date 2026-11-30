import re

from django import forms
from django.conf import settings
from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.core.audit import audit
from apps.core.forms import HoneypotFormMixin
from apps.core.models import AuditLog

from . import lockout
from .models import User
from .referral import REFERRAL_CODE_LENGTH, normalize_referral_code

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")
RESERVED_USERNAMES = {
    "admin", "administrateur", "mitrun", "support", "staff", "equipe", "moderateur",
    "back-office", "backoffice", "root", "system", "systeme", "aide", "contact",
    "connexion", "inscription", "deconnexion", "profil", "membres", "api", "static", "media",
}


class LoginForm(forms.Form):
    identifier = forms.CharField(
        label="Pseudo ou e-mail",
        max_length=254,
        widget=forms.TextInput(
            attrs={"autocomplete": "username", "autocapitalize": "none", "placeholder": "ex. arsene237", "autofocus": True}
        ),
    )
    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password", "placeholder": "Votre mot de passe"}),
    )

    error_messages = {
        "invalid": "Pseudo, e-mail ou mot de passe incorrect.",
        "locked": "Trop de tentatives : ce compte est bloqué pendant encore {minutes} min.",
    }

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        identifier = cleaned.get("identifier")
        password = cleaned.get("password")
        if not identifier or not password:
            return cleaned

        until = lockout.locked_until(identifier)
        if until:
            raise ValidationError(
                self.error_messages["locked"].format(minutes=lockout.minutes_left(until)), code="locked"
            )

        user = authenticate(self.request, username=identifier, password=password)
        if user is None:
            audit(AuditLog.Action.LOGIN_FAILED, request=self.request, message=lockout.normalize_identifier(identifier))
            newly_locked = lockout.register_failure(identifier)
            if newly_locked:
                audit(AuditLog.Action.LOCKOUT, request=self.request, message=lockout.normalize_identifier(identifier))
                raise ValidationError(
                    self.error_messages["locked"].format(minutes=lockout.minutes_left(newly_locked)), code="locked"
                )
            raise ValidationError(self.error_messages["invalid"], code="invalid")

        lockout.clear_failures(identifier)
        self.user_cache = user
        return cleaned

    def get_user(self):
        return self.user_cache


class RegisterForm(HoneypotFormMixin, forms.ModelForm):
    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        help_text="8 caractères minimum. Mélangez lettres, chiffres et symboles.",
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "placeholder": "8 caractères minimum", "data-password-meter": ""}
        ),
    )
    referral_code = forms.CharField(
        label="Code de parrainage",
        required=False,
        max_length=REFERRAL_CODE_LENGTH + 4,
        help_text="Facultatif.",
        widget=forms.TextInput(attrs={"placeholder": "ex. K7QM2XPA", "autocapitalize": "characters"}),
    )
    accept_terms = forms.BooleanField(
        label="J'ai lu et j'approuve les conditions générales",
        error_messages={"required": "Vous devez approuver les conditions générales pour créer un compte."},
    )

    class Meta:
        model = User
        fields = ("username", "email", "phone")
        labels = {"username": "Pseudo", "email": "Adresse e-mail", "phone": "Téléphone"}
        help_texts = {
            "username": "3 à 30 caractères : lettres, chiffres, point ou tiret bas.",
            "phone": "Facultatif.",
        }
        widgets = {
            "username": forms.TextInput(attrs={"autocomplete": "username", "autocapitalize": "none", "placeholder": "ex. arsene237", "autofocus": True}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "vous@exemple.com"}),
            "phone": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel", "placeholder": "6XX XX XX XX"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sponsor = None
        self.fields["email"].required = True

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if not USERNAME_RE.match(username):
            raise ValidationError("3 à 30 caractères : lettres sans accent, chiffres, point ou tiret bas.")
        if username.isdigit():
            raise ValidationError("Le pseudo doit contenir au moins une lettre.")
        if username.lower() in RESERVED_USERNAMES:
            raise ValidationError("Ce pseudo est réservé.")
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("Ce pseudo est déjà pris.")
        return username

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Un compte existe déjà avec cette adresse e-mail.")
        return email

    def clean_phone(self):
        return " ".join((self.cleaned_data.get("phone") or "").split())

    def clean_referral_code(self):
        code = normalize_referral_code(self.cleaned_data.get("referral_code"))
        if not code:
            return ""
        sponsor = User.objects.filter(referral_code=code, is_active=True).first()
        if sponsor is None:
            raise ValidationError("Ce code de parrainage n'existe pas.")
        self.sponsor = sponsor
        return code

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        if password:
            candidate = User(username=cleaned.get("username") or "", email=cleaned.get("email") or "")
            try:
                password_validation.validate_password(password, candidate)
            except ValidationError as error:
                self.add_error("password", error)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        user.referred_by = self.sponsor
        user.terms_accepted_at = timezone.now()
        user.terms_version = settings.MITRUN_TERMS_VERSION
        user.role = User.Role.ATHLETE
        if commit:
            user.save()
        return user
