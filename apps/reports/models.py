from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class Report(models.Model):
    """Signalement d'une publication, d'un commentaire, d'une story ou d'un membre."""

    class Reason(models.TextChoices):
        SPAM = "spam", "Spam ou publicité abusive"
        HARASSMENT = "harassment", "Harcèlement ou propos haineux"
        INAPPROPRIATE = "inappropriate", "Contenu choquant ou inapproprié"
        FALSE = "false", "Fausse information"
        SCAM = "scam", "Arnaque ou fraude"
        OTHER = "other", "Autre"

    class Status(models.TextChoices):
        OPEN = "open", "À traiter"
        DISMISSED = "dismissed", "Classé sans suite"
        ACTIONED = "actioned", "Contenu masqué"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="signalé par", on_delete=models.CASCADE, related_name="reports_sent")
    content_type = models.ForeignKey(ContentType, verbose_name="type d'objet", on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField("identifiant de l'objet")
    target = GenericForeignKey("content_type", "object_id")
    target_label = models.CharField("objet signalé", max_length=200)
    reason = models.CharField("motif", max_length=15, choices=Reason.choices)
    details = models.TextField("précisions", max_length=1000, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="traité par", null=True, blank=True, on_delete=models.SET_NULL, related_name="reports_handled"
    )
    handled_at = models.DateTimeField("traité le", null=True, blank=True)
    # Calculée par la base : l'auteur tant que le signalement est ouvert, vide sinon. La règle
    # d'unicité porte sur cette colonne, car MySQL n'accepte pas les index conditionnels.
    open_reporter = models.GeneratedField(
        expression=models.Case(models.When(status="open", then=models.F("reporter"))),
        output_field=models.BigIntegerField(null=True),
        db_persist=True,
        verbose_name="auteur (signalement ouvert)",
    )
    created_at = models.DateTimeField("signalé le", auto_now_add=True)

    class Meta:
        verbose_name = "signalement"
        verbose_name_plural = "signalements"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["content_type", "object_id"])]
        constraints = [
            # Un seul signalement ouvert par membre et par contenu (voir open_reporter).
            models.UniqueConstraint(fields=["open_reporter", "content_type", "object_id"], name="one_open_report_per_target")
        ]

    def __str__(self) -> str:
        return f"{self.get_reason_display()} · {self.target_label}"


class ReportModerationHistory(models.Model):
    """Trace de chaque décision de modération sur un signalement."""

    report = models.ForeignKey(Report, verbose_name="signalement", on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre de l'équipe", null=True, on_delete=models.SET_NULL)
    action = models.CharField("décision", max_length=10, choices=Report.Status.choices)
    note = models.CharField("note", max_length=255, blank=True)
    created_at = models.DateTimeField("le", auto_now_add=True)

    class Meta:
        verbose_name = "historique de modération"
        verbose_name_plural = "historique de modération"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_action_display()} · {self.report}"
