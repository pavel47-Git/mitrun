import csv
from functools import wraps

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.accounts.decorators import member_required
from apps.core.navigation import optional_reverse
from apps.finance.options import boost_end, is_boosted, is_verified, verified_until
from apps.professional_profiles.models import Activity
from apps.professional_profiles.services import pro_profiles, validated_activities

from . import health, panels, stats

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

# Raccourcis de gestion par métier (cahier des charges 11.2).
SHORTCUTS = {
    "common": (
        ("Mes offres", "bolt", "offers:mine", "Forfaits, abonnements et souscriptions"),
        ("Booster & Vérifié", "verified", "finance:pro_options", "Visibilité et confiance"),
        ("Mes avis", "star", "reviews:mine", "Ce que disent tes clients"),
    ),
    Activity.COACH: (
        ("Mon profil coach", "stopwatch", "pro:coach_profile", "Disciplines, tarif horaire de base, présentation"),
    ),
    Activity.FACILITY_MANAGER: (
        ("Mes espaces", "pitch", "facilities:mine", "Publier, modifier, horaires"),
        ("Réservations reçues", "calendar", "bookings:received", "Confirmer ou refuser"),
    ),
    Activity.SELLER: (
        ("Ma boutique", "store", "marketplace:my_shop", "Nom, ville, téléphone"),
        ("Mes produits", "grid", "marketplace:my_products", "Stock, photos, visibilité"),
        ("Commandes reçues", "cart", "marketplace:orders_received", "Préparer et expédier"),
    ),
    Activity.ORGANIZER: (
        ("Mes événements", "trophy", "events:organized", "Créer, publier, inscrits"),
    ),
}
OFFER_ACTIVITIES = (Activity.COACH, Activity.FACILITY_MANAGER)


def pro_space_required(view_func):
    """Réservé aux membres qui ont au moins une activité pro validée."""

    @wraps(view_func)
    @member_required
    def wrapped(request, *args, **kwargs):
        if not validated_activities(request.user):
            messages.info(request, "L'espace pro s'ouvre dès qu'une activité professionnelle est validée par l'équipe.")
            return redirect("pro:apply")
        return view_func(request, *args, **kwargs)

    return wrapped


def shortcuts_for(user) -> list[dict]:
    activities = validated_activities(user)
    entries = []
    for label, icon, route, text in SHORTCUTS["common"]:
        if route == "offers:mine" and not any(activity in OFFER_ACTIVITIES for activity in activities):
            continue
        entries.append((label, icon, route, text))
    for activity in activities:
        entries.extend(SHORTCUTS.get(activity, ()))
    return [
        {"label": label, "icon": icon, "url": url, "text": text}
        for label, icon, route, text in entries
        if (url := optional_reverse(route))
    ]


@pro_space_required
def home(request):
    user = request.user
    payload = stats.live_payload(user)
    return render(
        request,
        "pro_space/home.html",
        {
            "health": health.compute(user),
            "panel": panels.role_panel(user),
            "payload": payload,
            "kpis": payload["kpis"],
            "shortcuts": shortcuts_for(user),
            "profiles": pro_profiles(user),
            "revenue": stats.revenue_summary(user),
            "franchise": stats.franchise_progress(user),
            "is_verified": is_verified(user),
            "is_boosted": is_boosted(user),
            "boost_end": boost_end(user),
            "verified_until": verified_until(user),
        },
    )


@never_cache
@pro_space_required
@require_GET
def live(request):
    """Données rafraîchies toutes les 10 s par la page (JSON)."""
    return JsonResponse(stats.live_payload(request.user))


@pro_space_required
def revenue(request):
    user = request.user
    page = Paginator(stats.transactions(user), 20).get_page(request.GET.get("page"))
    return render(
        request,
        "pro_space/revenue.html",
        {"summary": stats.revenue_summary(user), "franchise": stats.franchise_progress(user), "page": page},
    )


def _safe(value) -> str:
    """Neutralise les cellules qui seraient lues comme des formules par un tableur."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def _csv_response(filename: str) -> tuple[HttpResponse, csv.writer]:
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("﻿")  # BOM : accents corrects à l'ouverture dans Excel
    return response, csv.writer(response, delimiter=";")


@pro_space_required
@require_GET
def export_transactions(request):
    response, writer = _csv_response(f"mitrun-transactions-{timezone.localdate():%Y%m%d}.csv")
    writer.writerow(["Date", "Reçu", "Objet", "Payeur", "Moyen", "Brut (XAF)", "Commission (XAF)", "Net (XAF)", "Démarrage offert", "Statut"])
    for entry in stats.transactions(request.user).iterator(chunk_size=500):
        payment = entry.payment
        receipt = getattr(payment, "receipt", None)
        writer.writerow(
            [
                timezone.localtime(entry.created_at).strftime("%d/%m/%Y %H:%M"),
                _safe(receipt.number if receipt else ""),
                _safe(payment.description),
                _safe(payment.payer.username),
                _safe(payment.get_method_display()),
                int(entry.gross),
                int(entry.commission),
                int(entry.net),
                "oui" if entry.franchise_applied else "non",
                "remboursé" if entry.refunded_at else "encaissé",
            ]
        )
    return response


@pro_space_required
@require_GET
def export_stats(request):
    try:
        days = min(366, max(7, int(request.GET.get("jours", 90))))
    except ValueError:
        days = 90
    series = stats.daily_series(request.user, days)
    response, writer = _csv_response(f"mitrun-statistiques-{days}j-{timezone.localdate():%Y%m%d}.csv")
    writer.writerow(["Jour", "Revenu net (XAF)", "Activité (commandes, réservations, souscriptions, inscriptions)", "Visites uniques", "Nouveaux abonnés"])
    for index, day in enumerate(series["days"]):
        writer.writerow([day, series["net"][index], series["activity"][index], series["visits"][index], series["followers"][index]])
    return response
