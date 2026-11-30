"""
Actions métier du back-office. Chaque fonction applique une décision avec les
services existants (mêmes règles que sur le site), écrit au journal d'audit et
renvoie le message affiché à l'équipe. Un refus lève BackofficeError.
"""

from django.db import transaction
from django.utils import timezone

from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.events.models import SportEvent
from apps.events.services import EventError, cancel_event
from apps.finance import options
from apps.finance.models import VerificationRequest
from apps.professional_profiles.services import ApplicationError, approve_application, reject_application
from apps.reports.models import Report
from apps.reports.services import ReportError, moderate

from .registry import BackofficeError


def _log(request, target, message: str, **metadata):
    audit(AuditLog.Action.UPDATE, request=request, target=target, message=f"Back-office · {message}", **metadata)


# --- Membres ------------------------------------------------------------------------------------


def deactivate_member(request, member, message=""):
    if member.pk == request.user.pk:
        raise BackofficeError("Tu ne peux pas désactiver ton propre compte.")
    if member.is_superuser and not request.user.is_superuser:
        raise BackofficeError("Seul un super-administrateur peut désactiver ce compte.")
    member.is_active = False
    member.save(update_fields=["is_active"])
    _log(request, member, "Compte désactivé", reason=message)
    return f"Le compte @{member.username} est désactivé : il ne peut plus se connecter."


def activate_member(request, member, message=""):
    member.is_active = True
    member.save(update_fields=["is_active"])
    _log(request, member, "Compte réactivé")
    return f"Le compte @{member.username} est réactivé."


# --- Demandes pro et badge Vérifié --------------------------------------------------------------


def approve_pro(request, application, message=""):
    try:
        with transaction.atomic():
            approve_application(application, request.user, request=request, message=message)
    except ApplicationError as error:
        raise BackofficeError(str(error)) from error
    return f"Demande de @{application.user.username} acceptée. Le membre est notifié."


def reject_pro(request, application, message=""):
    try:
        with transaction.atomic():
            reject_application(application, request.user, message, request=request)
    except ApplicationError as error:
        raise BackofficeError(str(error)) from error
    return f"Demande de @{application.user.username} refusée. Le motif lui a été envoyé."


def approve_badge(request, verification, message=""):
    try:
        with transaction.atomic():
            options.approve_verification(verification, request.user, message, http_request=request)
    except options.OptionError as error:
        raise BackofficeError(str(error)) from error
    return f"Badge Vérifié accordé à @{verification.user.username}."


def reject_badge(request, verification, message=""):
    try:
        with transaction.atomic():
            options.reject_verification(verification, request.user, message, http_request=request)
    except options.OptionError as error:
        raise BackofficeError(str(error)) from error
    return f"Badge refusé : @{verification.user.username} est remboursé."


def badge_pending(verification) -> bool:
    return verification.status == VerificationRequest.Status.PENDING


# --- Modération ---------------------------------------------------------------------------------


def report_hide(request, report, message=""):
    try:
        moderate(report, request.user, Report.Status.ACTIONED, message)
    except ReportError as error:
        raise BackofficeError(str(error)) from error
    return "Contenu masqué : tous les signalements ouverts sur ce contenu sont traités."


def report_dismiss(request, report, message=""):
    try:
        moderate(report, request.user, Report.Status.DISMISSED, message)
    except ReportError as error:
        raise BackofficeError(str(error)) from error
    return "Signalement classé sans suite."


def report_open(report) -> bool:
    return report.status == Report.Status.OPEN


def hide_content(request, obj, message=""):
    type(obj).objects.filter(pk=obj.pk).update(is_hidden=True)
    _log(request, obj, f"{obj._meta.verbose_name.capitalize()} masqué(e)", reason=message)
    return f"{obj._meta.verbose_name.capitalize()} masqué(e) : invisible pour les membres."


def show_content(request, obj, message=""):
    type(obj).objects.filter(pk=obj.pk).update(is_hidden=False)
    _log(request, obj, f"{obj._meta.verbose_name.capitalize()} rétabli(e)")
    return f"{obj._meta.verbose_name.capitalize()} rétabli(e) : à nouveau visible."


def is_hidden(obj) -> bool:
    return bool(getattr(obj, "is_hidden", False))


def is_visible(obj) -> bool:
    return not is_hidden(obj)


# --- Messages de contact -------------------------------------------------------------------------


def contact_handled(request, contact, message=""):
    contact.is_handled = True
    contact.save(update_fields=["is_handled"])
    _log(request, contact, "Message de contact traité")
    return "Message marqué comme traité."


def contact_reopen(request, contact, message=""):
    contact.is_handled = False
    contact.save(update_fields=["is_handled"])
    _log(request, contact, "Message de contact rouvert")
    return "Message remis dans la liste « à traiter »."


# --- Événements et Booster ----------------------------------------------------------------------


def event_cancel(request, event, message=""):
    try:
        touched = cancel_event(event, request.user, message)
    except EventError as error:
        raise BackofficeError(str(error)) from error
    _log(request, event, "Événement annulé", reason=message, registrations=touched)
    return f"Événement annulé. {touched} inscrit{'s' if touched > 1 else ''} prévenu{'s' if touched > 1 else ''} et remboursé{'s' if touched > 1 else ''} si besoin."


def event_open(event) -> bool:
    return event.status in (SportEvent.Status.DRAFT, SportEvent.Status.PUBLISHED)


def booster_stop(request, boost, message=""):
    boost.is_cancelled = True
    boost.save(update_fields=["is_cancelled"])
    _log(request, boost, "Booster arrêté", reason=message)
    return "Booster arrêté : les offres de ce pro ne sont plus mises en avant."


def booster_running(boost) -> bool:
    return not boost.is_cancelled and boost.ends_at > timezone.now()
