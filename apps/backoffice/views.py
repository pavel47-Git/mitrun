"""
Back-office de l'équipe ( /back-office/ ), réservé aux membres is_staff.

Pages : vue d'ensemble, pilotage, modération, paramètres économiques, visuels du
site, et pour chacune des 29 sections du registre : liste (recherche, filtres,
pagination), fiche, création, modification, suppression et actions métier.
Chaque création, modification, suppression et décision est inscrite au journal d'audit.
"""

from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts.decorators import staff_required
from apps.core.audit import audit
from apps.core.modal import panel_done, render_panel
from apps.core.models import AuditLog, SiteAsset
from apps.core.security import next_url_from_request
from apps.finance.models import PlatformSettings

from . import insights, overview
from .changes import diff, snapshot
from .deletion import deletion_plan
from .display import field_rows, render_cell
from .forms import DecisionForm, PlatformSettingsForm, SiteAssetForm, section_form_class
from .registry import PER_PAGE, PERIODS, BackofficeError, get_section

SHEETS = ("css/backoffice.css",)

# Image fournie avec MITRUN pour chaque visuel tant que l'équipe n'en a pas envoyé.
ASSET_DEFAULTS = {
    SiteAsset.Key.LOGO: "img/logo-mitrun.png",
    SiteAsset.Key.AUTH_IMAGE: "img/photos/auth.jpg",
    SiteAsset.Key.HOME_VISUAL: "img/photos/athlete.jpg",
    SiteAsset.Key.BOOSTER_VIDEO: "",
    SiteAsset.Key.BOOSTER_POSTER: "img/photos/athlete.jpg",
    SiteAsset.Key.ABOUT_PHOTO: "img/photos/communaute.jpg",
    SiteAsset.Key.DEFAULT_FACILITY: "img/photos/espace.jpg",
    SiteAsset.Key.DEFAULT_EVENT: "img/photos/evenement.jpg",
}
ASSET_HELP = {
    SiteAsset.Key.LOGO: "Dans la pastille ronde de l'en-tête, du pied de page, des fenêtres et des reçus. PNG à fond transparent conseillé.",
    SiteAsset.Key.AUTH_IMAGE: "À gauche des fenêtres de connexion et d'inscription (portrait).",
    SiteAsset.Key.HOME_VISUAL: "Grand visuel en tête de l'accueil.",
    SiteAsset.Key.BOOSTER_VIDEO: "Fond animé de la carte Booster : une vidéo courte et légère (150 Ko visés).",
    SiteAsset.Key.BOOSTER_POSTER: "Image affichée avant le chargement de la vidéo Booster.",
    SiteAsset.Key.ABOUT_PHOTO: "Photo de la page « Découvrir Mitrun ».",
    SiteAsset.Key.DEFAULT_FACILITY: "Quand un espace n'a pas de photo de couverture.",
    SiteAsset.Key.DEFAULT_EVENT: "Quand un événement n'a pas de photo de couverture.",
}


def _section_or_404(key: str):
    section = get_section(key)
    if section is None:
        raise Http404("Section inconnue.")
    return section


def _object_or_404(section, pk):
    return get_object_or_404(section.base_queryset(), pk=pk)


def _audit(request, action, target, section, message: str, **metadata):
    audit(action, request=request, target=target, message=f"Back-office · {section.label} · {message}", **metadata)


# --- Tableau de bord, pilotage, modération ------------------------------------------------------


@staff_required
def dashboard(request):
    counts = overview.todo_counts()
    return render(
        request,
        "backoffice/dashboard.html",
        {
            "snap": insights.snapshot(),
            "todo": overview.todo_items(counts),
            "todo_total": sum(counts.values()),
            "activity": overview.recent_activity(),
            "nav_active": "dashboard",
        },
    )


@never_cache
@staff_required
@require_GET
def live(request):
    """Chiffres clés du centre de contrôle, rafraîchis par la page toutes les 30 s (JSON)."""
    return JsonResponse(insights.live())


@staff_required
def pilotage(request):
    try:
        days = int(request.GET.get("jours", overview.PILOT_PERIODS[0]))
    except ValueError:
        days = overview.PILOT_PERIODS[0]
    data = overview.pilot(days)
    return render(
        request,
        "backoffice/pilotage.html",
        {
            "data": data,
            "chart_data": {"series": data["series"]},
            "periods": overview.PILOT_PERIODS,
            "nav_active": "pilotage",
        },
    )


@staff_required
def moderation(request):
    return render(
        request,
        "backoffice/moderation.html",
        {
            "queue": overview.moderation_queue(),
            "hidden": overview.hidden_content(),
            "stats": overview.moderation_stats(),
            "nav_active": "moderation",
        },
    )


# --- Sections génériques ------------------------------------------------------------------------


def _querystring(params: dict, **changes) -> str:
    merged = {key: value for key, value in {**params, **changes}.items() if value not in (None, "")}
    return f"?{urlencode(merged)}" if merged else "?"


@staff_required
def section_list(request, key):
    section = _section_or_404(key)
    queryset = section.base_queryset()
    query = request.GET.get("q", "").strip()[:100]
    queryset = section.search_queryset(queryset, query)

    active_filters = {}
    filters = []
    for item in section.filters:
        raw = request.GET.get(item.field, "")
        if raw:
            queryset = item.apply(queryset, raw)
            active_filters[item.field] = raw
        filters.append({"name": item.field, "label": item.label, "options": item.options(section.model), "value": raw})
    period = request.GET.get("periode", "")
    if section.date_field and period in dict(PERIODS):
        queryset = section.period_queryset(queryset, period)
    else:
        period = ""

    paginator = Paginator(queryset, PER_PAGE)
    page = paginator.get_page(request.GET.get("page"))
    params = {"q": query, "periode": period, **active_filters}
    rows = [
        {
            "obj": obj,
            "url": reverse("backoffice:detail", args=[section.key, obj.pk]),
            "cells": [
                (column.label, render_cell(column, obj, plain=index == 0))
                for index, column in enumerate(section.columns)
            ],
            "actions": [action for action in section.actions if action.available(obj) and not action.message_required],
        }
        for obj in page.object_list
    ]
    return render(
        request,
        "backoffice/list.html",
        {
            "section": section,
            "rows": rows,
            "page": page,
            "query": query,
            "filters": filters,
            "period": period,
            "periods": PERIODS if section.date_field else (),
            "filtered": bool(query or active_filters or period),
            "total": paginator.count,
            "prev_query": _querystring(params, page=page.previous_page_number()) if page.has_previous() else "",
            "next_query": _querystring(params, page=page.next_page_number()) if page.has_next() else "",
            "current_query": _querystring(params, page=page.number if page.number > 1 else None),
            "panel": section.panel() if section.panel else "",
            "nav_active": section.key,
        },
    )


@staff_required
def section_detail(request, key, pk):
    section = _section_or_404(key)
    obj = _object_or_404(section, pk)
    actions = [action for action in section.actions if action.available(obj)]
    return render(
        request,
        "backoffice/detail.html",
        {
            "section": section,
            "obj": obj,
            "title": section.object_title(obj),
            "rows": field_rows(obj, section.detail_fields),
            "actions": actions,
            "public_url": section.link(obj),
            "history": obj.history.select_related("actor") if key == "signalements" else None,
            "nav_active": section.key,
        },
    )


@staff_required
@require_http_methods(["GET", "POST"])
def section_create(request, key):
    section = _section_or_404(key)
    if not section.can_create:
        raise Http404("Création impossible dans cette section.")
    form_class = section_form_class(section, creating=True)
    form = form_class(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            obj = form.save()
        _audit(request, AuditLog.Action.CREATE, obj, section, "Création", fields=sorted(form.changed_data))
        messages.success(request, f"{section.singular[:1].upper()}{section.singular[1:]} ajouté(e).")
        return redirect("backoffice:detail", key=section.key, pk=obj.pk)
    return render(
        request,
        "backoffice/form.html",
        {"section": section, "form": form, "obj": None, "nav_active": section.key},
        status=400 if request.method == "POST" else 200,
    )


@staff_required
@require_http_methods(["GET", "POST"])
def section_edit(request, key, pk):
    section = _section_or_404(key)
    if not section.can_edit:
        raise Http404("Cette section est en lecture seule.")
    obj = _object_or_404(section, pk)
    form_class = section_form_class(section, creating=False)
    form = form_class(request.POST or None, request.FILES or None, instance=obj, user=request.user)
    if request.method == "POST":
        before = snapshot(obj, form.fields.keys())
        if form.is_valid():
            with transaction.atomic():
                obj = form.save()
            changes = diff(before, snapshot(obj, form.fields.keys()))
            if changes:
                _audit(request, AuditLog.Action.UPDATE, obj, section, "Modification", changes=changes)
                messages.success(request, "Modifications enregistrées.")
            else:
                messages.info(request, "Aucune modification.")
            return redirect("backoffice:detail", key=section.key, pk=obj.pk)
    return render(
        request,
        "backoffice/form.html",
        {"section": section, "form": form, "obj": obj, "nav_active": section.key},
        status=400 if request.method == "POST" else 200,
    )


@staff_required
@require_http_methods(["GET", "POST"])
def section_delete(request, key, pk):
    section = _section_or_404(key)
    if not section.can_delete:
        raise Http404("Suppression impossible dans cette section.")
    obj = _object_or_404(section, pk)
    plan = deletion_plan(obj)
    list_url = reverse("backoffice:list", args=[section.key])
    if request.method == "POST":
        if not plan.allowed:
            return panel_done(request, message=plan.blocked, level="error", reload=True,
                              fallback=reverse("backoffice:detail", args=[section.key, obj.pk]))
        if obj == request.user:
            return panel_done(request, message="Tu ne peux pas supprimer ton propre compte ici.", level="error",
                              reload=True, fallback=reverse("backoffice:detail", args=[section.key, obj.pk]))
        label = str(obj)
        with transaction.atomic():
            _audit(request, AuditLog.Action.DELETE, obj, section, "Suppression",
                   removed=label[:200], cascade={name: count for name, count in plan.cascade})
            obj.delete()
        return panel_done(request, message=f"« {label[:80]} » supprimé(e).", redirect=list_url, fallback=list_url)
    return render_panel(
        request,
        "backoffice/_delete_panel.html",
        {"section": section, "obj": obj, "plan": plan},
        title=f"Supprimer · {section.label}",
        sheets=SHEETS,
    )


@require_POST
@staff_required
def section_action(request, key, pk, name):
    section = _section_or_404(key)
    obj = _object_or_404(section, pk)
    action = section.action(name)
    if action is None:
        raise Http404("Action inconnue.")
    fallback = reverse("backoffice:detail", args=[section.key, obj.pk])
    next_url = next_url_from_request(request, fallback=fallback)
    if not action.available(obj):
        messages.error(request, "Cette action n'est plus possible : l'élément a changé entre-temps.")
        return redirect(next_url)
    form = DecisionForm(request.POST)
    message = form.cleaned_data["message"].strip() if form.is_valid() else ""
    if action.message_required and not message:
        messages.error(request, f"{action.message_label or 'Le message'} : à remplir.")
        return redirect(fallback)
    try:
        confirmation = action.handler(request, obj, message)
    except BackofficeError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, confirmation)
    return redirect(next_url)


# --- Paramètres économiques ---------------------------------------------------------------------


@staff_required
@require_http_methods(["GET", "POST"])
def settings_view(request):
    current = PlatformSettings.load()
    form = PlatformSettingsForm(request.POST or None, instance=current)
    if request.method == "POST":
        before = snapshot(current, form.fields.keys())
        if form.is_valid():
            saved = form.save()
            changes = diff(before, snapshot(saved, form.fields.keys()))
            if changes:
                audit(AuditLog.Action.UPDATE, request=request, target=saved,
                      message="Back-office · Paramètres économiques", changes=changes)
                messages.success(request, "Paramètres enregistrés : ils s'appliquent dès maintenant.")
            else:
                messages.info(request, "Aucune modification.")
            return redirect("backoffice:settings")
    return render(
        request,
        "backoffice/settings.html",
        {"form": form, "settings_obj": current, "nav_active": "settings"},
        status=400 if request.method == "POST" else 200,
    )


# --- Visuels du site ----------------------------------------------------------------------------


def _asset_cards(forms_by_key=None):
    forms_by_key = forms_by_key or {}
    existing = {asset.key: asset for asset in SiteAsset.objects.all()}
    cards = []
    for key, label in SiteAsset.Key.choices:
        asset = existing.get(key)
        default = ASSET_DEFAULTS.get(key, "")
        cards.append(
            {
                "key": key,
                "label": label,
                "help": ASSET_HELP.get(key, ""),
                "asset": asset,
                "is_video": key == SiteAsset.Key.BOOSTER_VIDEO,
                "url": asset.file.url if asset and asset.file else (static(default) if default else ""),
                "custom": bool(asset and asset.file),
                "form": forms_by_key.get(key) or SiteAssetForm(key=key, initial={"alt": asset.alt if asset else ""}),
            }
        )
    return cards


@staff_required
def visuals(request):
    return render(request, "backoffice/visuals.html", {"cards": _asset_cards(), "nav_active": "visuels"})


@require_POST
@staff_required
def visual_upload(request, key):
    if key not in SiteAsset.Key.values:
        raise Http404("Emplacement inconnu.")
    form = SiteAssetForm(request.POST, request.FILES, key=key)
    if not form.is_valid():
        messages.error(request, "Le fichier n'a pas été accepté : corrige l'erreur indiquée.")
        return render(
            request,
            "backoffice/visuals.html",
            {"cards": _asset_cards({key: form}), "nav_active": "visuels", "focus": key},
            status=400,
        )
    asset = SiteAsset.objects.filter(key=key).first()
    old_name = asset.file.name if asset and asset.file else ""
    with transaction.atomic():
        if asset is None:
            asset = SiteAsset(key=key)
        asset.file = form.cleaned_data["file"]
        asset.alt = form.cleaned_data["alt"]
        asset.save()
    if old_name and old_name != asset.file.name:
        asset.file.storage.delete(old_name)
    audit(AuditLog.Action.UPDATE, request=request, target=asset, message=f"Back-office · Visuel remplacé : {asset.get_key_display()}")
    messages.success(request, f"{asset.get_key_display()} mis(e) à jour sur tout le site.")
    return redirect(f"{reverse('backoffice:visuals')}#visuel-{key}")


@require_POST
@staff_required
def visual_reset(request, key):
    asset = get_object_or_404(SiteAsset, key=key)
    label = asset.get_key_display()
    name = asset.file.name if asset.file else ""
    storage = asset.file.storage if asset.file else None
    audit(AuditLog.Action.DELETE, request=request, target=asset, message=f"Back-office · Visuel d'origine rétabli : {label}")
    asset.delete()
    if storage and name:
        storage.delete(name)
    messages.success(request, f"{label} : l'image d'origine de MITRUN est rétablie.")
    return redirect(f"{reverse('backoffice:visuals')}#visuel-{key}")
