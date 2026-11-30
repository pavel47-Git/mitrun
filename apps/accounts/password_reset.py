"""
« Mot de passe oublié » : le membre saisit son adresse e-mail, reçoit un lien
valable 2 heures, choisit un nouveau mot de passe, puis se connecte.

Sécurité :
- la page répond toujours « e-mail envoyé », que l'adresse existe ou non
  (impossible de deviner qui est inscrit) ;
- 5 demandes par heure et par adresse IP au maximum ;
- le lien ne sert qu'une fois (jeton Django lié au mot de passe actuel) ;
- le changement est inscrit au journal d'audit et lève un éventuel blocage de connexion.
"""

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator

from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.core.ratelimit import rate_limit

from . import lockout

TEMPLATE = "accounts/password_reset.html"


class ResetRequestForm(PasswordResetForm):
    email = forms.EmailField(
        label="Ton adresse e-mail",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "vous@exemple.com", "autofocus": True}),
    )


class NewPasswordForm(SetPasswordForm):
    new_password1 = forms.CharField(
        label="Nouveau mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "placeholder": "8 caractères minimum", "data-password-meter": ""}),
        help_text="8 caractères minimum. Mélangez lettres, chiffres et symboles.",
    )
    new_password2 = forms.CharField(
        label="Confirme le mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "placeholder": "Le même, une seconde fois"}),
    )

    def clean_new_password2(self):
        first = self.cleaned_data.get("new_password1")
        second = self.cleaned_data.get("new_password2")
        if first and second and first != second:
            raise forms.ValidationError("Les deux mots de passe ne sont pas identiques.")
        if second:
            password_validation.validate_password(second, self.user)
        return second


@method_decorator(rate_limit("password_reset"), name="dispatch")
class RequestView(auth_views.PasswordResetView):
    form_class = ResetRequestForm
    template_name = TEMPLATE
    email_template_name = "accounts/emails/password_reset.txt"
    html_email_template_name = "accounts/emails/password_reset.html"
    subject_template_name = "accounts/emails/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_sent")
    extra_context = {"step": "request"}


class SentView(auth_views.PasswordResetDoneView):
    template_name = TEMPLATE
    extra_context = {"step": "sent"}


class ConfirmView(auth_views.PasswordResetConfirmView):
    form_class = NewPasswordForm
    template_name = TEMPLATE
    success_url = reverse_lazy("accounts:password_reset_done")
    extra_context = {"step": "confirm"}

    def form_valid(self, form):
        response = super().form_valid(form)
        user = form.user
        # Un ancien blocage (5 échecs) ne doit pas empêcher la connexion avec le nouveau mot de passe.
        for identifier in (user.username, user.email):
            lockout.clear_failures(identifier)
        audit(AuditLog.Action.UPDATE, request=self.request, actor=user, target=user, message="Mot de passe réinitialisé")
        return response


class DoneView(auth_views.PasswordResetCompleteView):
    template_name = TEMPLATE
    extra_context = {"step": "done"}
