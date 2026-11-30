from django import forms

from .models import Report


class ReportForm(forms.Form):
    reason = forms.ChoiceField(
        label="Pourquoi signales-tu ce contenu ?",
        choices=Report.Reason.choices,
        widget=forms.RadioSelect,
        error_messages={"required": "Choisis un motif."},
    )
    details = forms.CharField(
        label="Précisions (facultatif)",
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Ce qui pose problème, en quelques mots"}),
    )
