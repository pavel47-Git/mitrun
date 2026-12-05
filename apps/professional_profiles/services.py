"""
Logique métier des activités professionnelles : demandes, validation par
l'équipe, activités validées et changement de compte (mode actif).
"""

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.notifications.services import notify, notify_staff

from .models import PROFILE_MODELS, Activity, ProfessionalApplication

ROLE_ICONS = {
    User.Role.ATHLETE: "user",
    User.Role.COACH: "stopwatch",
    User.Role.FACILITY_MANAGER: "pitch",
    User.Role.SELLER: "store",
    User.Role.ORGANIZER: "trophy",
}

# Message de bienvenue et de motivation envoyé à la validation (cahier des charges, 5.2).
WELCOME_MESSAGES = {
    Activity.COACH: (
        "Bienvenue dans l'équipe des coachs MITRUN ! Ton expérience peut faire progresser des "
        "dizaines de sportifs. Complète ton profil, crée ton premier forfait et partage ta passion : "
        "chaque séance compte."
    ),
    Activity.FACILITY_MANAGER: (
        "Ton activité de gestionnaire d'espace est validée. Publie tes terrains et tes salles, "
        "ouvre ton calendrier et accueille tes premières réservations : les sportifs t'attendent."
    ),
    Activity.SELLER: (
        "Ta boutique peut ouvrir ! Tes 10 premières ventes sont sans commission : c'est le moment "
        "de mettre en avant ton meilleur équipement et de te faire connaître."
    ),
    Activity.ORGANIZER: (
        "Bienvenue parmi les organisateurs MITRUN. Crée ton premier événement, rassemble la "
        "communauté et fais vibrer le sport camerounais."
    ),
}


class ApplicationError(Exception):
    pass


# --- Activités validées et mode actif ---------------------------------------------


def validated_activities(user) -> list[str]:
    """Activités pro actives du membre (le résultat est gardé sur l'objet le temps de la requête)."""
    if not user.is_authenticated:
        return []
    cached = getattr(user, "_validated_activities", None)
    if cached is not None:
        return cached
    activities = [
        activity
        for activity, model in PROFILE_MODELS.items()
        if model.objects.filter(user=user, is_active=True).exists()
    ]
    user._validated_activities = activities
    return activities


def forget_cache(user) -> None:
    if hasattr(user, "_validated_activities"):
        del user._validated_activities


def available_modes(user) -> list[dict]:
    """Comptes entre lesquels le membre peut basculer (perso + activités validées)."""
    roles = [User.Role.ATHLETE] + [User.Role(activity) for activity in validated_activities(user)]
    return [
        {
            "role": role.value,
            "label": "Compte personnel" if role == User.Role.ATHLETE else role.label,
            "icon": ROLE_ICONS[role],
            "active": user.role == role.value,
        }
        for role in roles
    ]


def pro_profiles(user) -> list:
    """Profils pro actifs du membre, dans l'ordre des activités."""
    profiles = []
    for activity, model in PROFILE_MODELS.items():
        profile = model.objects.filter(user=user, is_active=True).first()
        if profile is not None:
            profiles.append(profile)
    return profiles


def switch_mode(user, role: str, request=None) -> None:
    allowed = {mode["role"] for mode in available_modes(user)}
    if role not in allowed:
        raise ApplicationError("Ce compte n'est pas disponible.")
    if user.role == role:
        return
    previous = user.role
    user.role = role
    user.save(update_fields=["role"])
    audit(AuditLog.Action.ROLE_SWITCH, request=request, actor=user, target=user, previous=previous, current=role)


def ensure_valid_mode(user) -> bool:
    """Revient au compte personnel si l'activité du mode actif a été suspendue. Renvoie True si corrigé."""
    if not user.is_authenticated or user.role == User.Role.ATHLETE:
        return False
    if user.role in validated_activities(user):
        return False
    user.role = User.Role.ATHLETE
    user.save(update_fields=["role"])
    return True


# --- Demandes et décisions ------------------------------------------------------------


def submit_application(application: ProfessionalApplication, request=None) -> ProfessionalApplication:
    application.save()
    audit(
        AuditLog.Action.CREATE,
        request=request,
        actor=application.user,
        target=application,
        message=f"Demande pro : {application.get_activity_display()}",
    )
    notify_staff(
        Notification.Kind.PRO_APPLICATION,
        f"Nouvelle demande pro : {application.get_activity_display()}",
        f"@{application.user.username} demande l'activité {application.get_activity_display().lower()}.",
        url=reverse("pro:review_list"),
    )
    return application


def _profile_values(application: ProfessionalApplication) -> dict:
    values = {
        "application": application,
        "city": application.city,
        "phone": application.phone,
        "description": application.description,
        "useful_links": application.useful_links,
        "is_active": True,
    }
    if application.activity == Activity.COACH:
        values.update(
            discipline=application.discipline,
            disciplines=application.discipline_codes,
            experience_years=application.experience_years or 0,
            zone=application.zone,
            hourly_rate=application.hourly_rate,
        )
    elif application.activity == Activity.FACILITY_MANAGER:
        values["structure_name"] = application.structure_name
    elif application.activity == Activity.SELLER:
        values["business_name"] = application.structure_name
    elif application.activity == Activity.ORGANIZER:
        values["organization_name"] = application.structure_name
    return values


@transaction.atomic
def approve_application(application: ProfessionalApplication, reviewer, request=None, message: str = ""):
    application = ProfessionalApplication.objects.select_for_update().get(pk=application.pk)
    if not application.is_pending:
        raise ApplicationError("Cette demande a déjà été traitée.")
    model = PROFILE_MODELS[application.activity]
    profile, _ = model.objects.update_or_create(user=application.user, defaults=_profile_values(application))

    welcome = WELCOME_MESSAGES[application.activity]
    application.status = ProfessionalApplication.Status.APPROVED
    application.reviewed_by = reviewer
    application.reviewed_at = timezone.now()
    application.decision_message = message.strip() or welcome
    application.save(update_fields=["status", "reviewed_by", "reviewed_at", "decision_message"])
    forget_cache(application.user)

    audit(
        AuditLog.Action.PRO_DECISION,
        request=request,
        actor=reviewer,
        target=application,
        message=f"Acceptée : {application.get_activity_display()}",
        decision="approved",
    )
    body = welcome if not message.strip() else f"{welcome}\n\nMot de l'équipe : {message.strip()}"
    notify(
        application.user,
        Notification.Kind.PRO_APPROVED,
        f"Bienvenue, {application.get_activity_display().lower()} ! Ta demande est acceptée.",
        body,
        url=reverse("accounts:dashboard"),
    )
    return profile


@transaction.atomic
def reject_application(application: ProfessionalApplication, reviewer, reason: str, request=None):
    reason = (reason or "").strip()
    if not reason:
        raise ApplicationError("Indiquez le motif du refus : il sera envoyé au membre.")
    application = ProfessionalApplication.objects.select_for_update().get(pk=application.pk)
    if not application.is_pending:
        raise ApplicationError("Cette demande a déjà été traitée.")
    application.status = ProfessionalApplication.Status.REJECTED
    application.reviewed_by = reviewer
    application.reviewed_at = timezone.now()
    application.decision_message = reason
    application.save(update_fields=["status", "reviewed_by", "reviewed_at", "decision_message"])

    audit(
        AuditLog.Action.PRO_DECISION,
        request=request,
        actor=reviewer,
        target=application,
        message=f"Refusée : {application.get_activity_display()}",
        decision="rejected",
    )
    notify(
        application.user,
        Notification.Kind.PRO_REJECTED,
        f"Ta demande « {application.get_activity_display()} » n'a pas été retenue",
        f"Motif : {reason}\n\nTu peux corriger ta demande et la renvoyer à tout moment.",
        url=reverse("pro:apply"),
    )
    return application
