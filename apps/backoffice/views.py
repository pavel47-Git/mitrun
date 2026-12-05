"""
Back-office de l'équipe ( /back-office/ ), réservé aux membres is_staff.

Pages : vue d'ensemble, pilotage, modération, paramètres économiques, visuels du
site, et pour chacune des 29 sections du registre : liste (recherche, filtres,
pagination), fiche, création, modification, suppression et actions métier.
Chaque création, modification, suppression et décision est inscrite au journal d'audit.
"""

import csv
from urllib.parse import urlencode

from django.contrib import messages
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts.decorators import staff_required
from apps.core.audit import audit
from apps.core.modal import panel_done, render_panel
from apps.core import image_history, media_catalog
from apps.core.assets import asset_mode, asset_url, forget_modes, mode_for, set_mode
from apps.core.models import AuditLog, DisplayMode, FeaturedItem, ImageVersion, SiteAsset, SiteAssetVersion, SiteBanner
from apps.core.security import next_url_from_request
from apps.finance.models import PlatformSettings

from . import insights, overview, stats
from .changes import diff, snapshot
from .deletion import deletion_plan
from .display import field_rows, render_cell
from .forms import DecisionForm, DisplayModeForm, ImageReplaceForm, PlatformSettingsForm, SiteAssetForm, section_form_class
from .registry import PER_PAGE, PERIODS, BackofficeError, get_section

SHEETS = ("css/backoffice.css",)

# Image fournie avec MITRUN pour chaque visuel tant que l'équipe n'en a pas envoyé (catalogue central).
ASSET_DEFAULTS = {slot.key: slot.default for slot in media_catalog.SLOTS}
ASSET_HELP = {slot.key: slot.help for slot in media_catalog.SLOTS}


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
    period = stats.clean_period(request.GET.get("periode"))
    board = stats.overview(period)
    return render(
        request,
        "backoffice/dashboard.html",
        {
            "snap": insights.snapshot(),
            "board": board,
            "charts": {
                **board["charts"],
                "methods": stats.pie(
                    [{"label": method["label"], "value": method["total"], "tone": method["tone"]}
                     for method in board["finances"]["methods"]],
                    unit="XAF", caption="XAF encaissés",
                ),
                "accounts": stats.pie(stats.account_split(), unit="compte(s)", caption="comptes"),
            },
            "period": period,
            "periods": stats.PERIODS,
            "todo": overview.todo_items(counts),
            "todo_total": sum(counts.values()),
            "activity": overview.recent_activity(),
            "nav_active": "dashboard",
        },
    )


@staff_required
def stats_index(request):
    """Statistiques et rapports : une carte par rubrique, le pilotage et les rapports CSV."""
    period = stats.clean_period(request.GET.get("periode"))
    board = stats.overview(period)
    return render(
        request,
        "backoffice/stats_index.html",
        {
            "board": board,
            "domains": [
                {"key": key, "label": label, "icon": icon, "url": reverse("backoffice:stats", args=[key]),
                 "card": next((card for card in board["cards"] if card["key"] == key), None)}
                for key, label, icon in stats.DOMAIN_META
            ],
            "finances": board["finances"],
            "nav_active": "statistiques",
        },
    )


@staff_required
def stats_page(request, domain):
    if domain not in stats.DOMAINS:
        raise Http404("Rubrique inconnue.")
    period = stats.clean_period(request.GET.get("periode"))
    data = stats.domain(domain, period)
    if request.GET.get("format") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="mitrun-{domain}-{period}.csv"'
        response.write("﻿")  # Excel reconnaît l'UTF-8 (accents)
        writer = csv.writer(response, delimiter=";")
        for row in stats.csv_rows(data):
            writer.writerow(row)
        return response
    return render(
        request,
        "backoffice/stats.html",
        {
            "data": data,
            "charts": {item["key"]: item["spec"] for item in data["charts"]},
            "period": period,
            "periods": stats.PERIODS,
            "nav_active": f"stats-{domain}",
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
            "images": _image_rows(section, obj),
            "nav_active": section.key,
        },
    )


def _image_fields(section) -> list:
    """Champs image modifiables d'une section (photo, bannière, couverture…)."""
    from django.db import models as dj_models

    names = set(section.fields or ()) | set(section.create_fields or ())
    return [
        field for field in section.model._meta.concrete_fields
        if isinstance(field, dj_models.ImageField) and field.name in names
    ]


def _image_rows(section, obj) -> list[dict]:
    rows = []
    for field in _image_fields(section):
        value = getattr(obj, field.name)
        default_key = media_catalog.content_default_key(obj._meta.label_lower, field.name)
        mode = mode_for(obj, field.name)
        state = image_history.history(obj, field.name)
        rows.append({
            "name": field.name,
            "label": str(field.verbose_name)[:1].upper() + str(field.verbose_name)[1:],
            "url": value.url if value else "",
            "default_url": asset_url(default_key) if default_key else "",
            "default_mono": bool(default_key) and asset_mode(default_key) == DisplayMode.MONO,
            "mono": mode == DisplayMode.MONO,
            "mode": mode,
            "required": not field.blank,
            "form": ImageReplaceForm(prefix=f"img-{field.name}"),
            **state,
        })
    return rows


def _image_target(request, key, pk, field):
    """Section modifiable, élément et champ image connus, sinon 404."""
    section = _section_or_404(key)
    if not section.can_edit:
        raise Http404("Cette section est en lecture seule.")
    obj = _object_or_404(section, pk)
    image_field = next((item for item in _image_fields(section) if item.name == field), None)
    if image_field is None:
        raise Http404("Image inconnue.")
    label = str(image_field.verbose_name)
    fallback = f"{reverse('backoffice:detail', args=[section.key, obj.pk])}#image-{field}"
    return section, obj, label[:1].upper() + label[1:], fallback


@require_POST
@staff_required
def image_replace(request, key, pk, field):
    """Remplace une image d'un contenu ; l'ancienne reste dans l'historique de la fiche."""
    section, obj, label, fallback = _image_target(request, key, pk, field)
    form = ImageReplaceForm(request.POST, request.FILES, prefix=f"img-{field}")
    if not form.is_valid():
        errors = " ".join(str(error) for error in form.errors.get("file", [])) or "Choisis une image."
        messages.error(request, f"{label} : {errors}")
        return redirect(fallback)
    before = image_history.current_name(obj, field)
    version = image_history.replace(obj, field, form.cleaned_data["file"], request.user)
    _audit(request, AuditLog.Action.UPDATE, obj, section, f"Image remplacée : {label}",
           changes={field: [before or "image par défaut", version.name]}, version=version.pk)
    messages.success(request, f"{label} : nouvelle image en ligne. L'ancienne reste dans l'historique.")
    return redirect(fallback)


def _image_put_online(request, section, obj, field, label, name, message):
    before = image_history.current_name(obj, field)
    try:
        changed = image_history.put_online(obj, field, name)
    except ValueError:
        messages.error(request, f"{label} : cette image est obligatoire, elle ne peut pas être retirée.")
        return
    if not changed:
        messages.info(request, f"{label} : cette image est déjà en ligne.")
        return
    _audit(request, AuditLog.Action.UPDATE, obj, section, f"{message} : {label}",
           changes={field: [before or "image par défaut", name or "image par défaut"]})
    shown = "l'image par défaut du site" if not name else "l'image choisie"
    messages.success(request, f"{label} : {message.lower()}, {shown} est en ligne.")


@require_POST
@staff_required
def image_undo(request, key, pk, field):
    section, obj, label, fallback = _image_target(request, key, pk, field)
    slot = image_history.slot_for(obj, field)
    if slot is None or not image_history.history(obj, field)["can_undo"]:
        messages.info(request, f"{label} : aucun changement à annuler.")
        return redirect(fallback)
    _image_put_online(request, section, obj, field, label, slot.previous_name, "Changement annulé")
    return redirect(fallback)


@require_POST
@staff_required
def image_original(request, key, pk, field):
    section, obj, label, fallback = _image_target(request, key, pk, field)
    slot = image_history.slot_for(obj, field)
    if slot is None:
        messages.info(request, f"{label} : l'image d'origine est déjà en ligne.")
        return redirect(fallback)
    _image_put_online(request, section, obj, field, label, slot.original_name, "Image d'origine restaurée")
    return redirect(fallback)


@require_POST
@staff_required
def image_restore(request, key, pk, field, version_id):
    section, obj, label, fallback = _image_target(request, key, pk, field)
    slot = image_history.slot_for(obj, field)
    version = get_object_or_404(ImageVersion, pk=version_id, slot=slot) if slot else None
    if version is None:
        raise Http404("Version inconnue.")
    _image_put_online(request, section, obj, field, label, version.name, "Version remise en ligne")
    return redirect(fallback)


@require_POST
@staff_required
def image_clear(request, key, pk, field):
    """Retire l'image personnalisée : le site affiche l'image par défaut (le fichier reste dans l'historique)."""
    section, obj, label, fallback = _image_target(request, key, pk, field)
    if not image_history.current_name(obj, field):
        messages.info(request, f"{label} : l'image par défaut est déjà affichée.")
        return redirect(fallback)
    _image_put_online(request, section, obj, field, label, "", "Image retirée")
    return redirect(fallback)


@require_POST
@staff_required
def image_version_delete(request, key, pk, field, version_id):
    """Supprime définitivement un fichier de l'historique (jamais celui en ligne, l'original ni l'image d'« Annuler »)."""
    section, obj, label, fallback = _image_target(request, key, pk, field)
    slot = image_history.slot_for(obj, field)
    version = get_object_or_404(ImageVersion, pk=version_id, slot=slot) if slot else None
    if version is None:
        raise Http404("Version inconnue.")
    if image_history.version_in_use(version):
        messages.error(request, f"{label} : cette version est utilisée (en ligne, d'origine ou rétablie par « Annuler »).")
        return redirect(fallback)
    name = version.name
    version.delete()
    if not ImageVersion.objects.filter(name=name).exists():
        default_storage.delete(name)
    _audit(request, AuditLog.Action.DELETE, obj, section, f"Version d'image supprimée : {label}", removed=name)
    messages.success(request, f"{label} : version supprimée de l'historique.")
    return redirect(fallback)


@require_POST
@staff_required
def image_mode(request, key, pk, field):
    """Passe une image en couleur ou en noir et blanc, en un clic (le fichier n'est pas touché)."""
    section = _section_or_404(key)
    if not section.can_edit:
        raise Http404("Cette section est en lecture seule.")
    obj = _object_or_404(section, pk)
    if field not in {item.name for item in _image_fields(section)}:
        raise Http404("Image inconnue.")
    fallback = reverse("backoffice:detail", args=[section.key, obj.pk])
    next_url = next_url_from_request(request, fallback=fallback)
    form = DisplayModeForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choisis « Couleur » ou « Noir et blanc ».")
        return redirect(next_url)
    mode = form.cleaned_data["mode"]
    label = DisplayMode(mode).label
    before = mode_for(obj, field)
    if set_mode(obj, field, mode, request.user):
        _audit(request, AuditLog.Action.UPDATE, obj, section, "Mode d'affichage",
               changes={f"{field} (mode d'affichage)": [str(DisplayMode(before).label), str(label)]})
        messages.success(request, f"Image affichée en {str(label).lower()} sur tout le site.")
    else:
        messages.info(request, f"L'image est déjà affichée en {str(label).lower()}.")
    return redirect(next_url)


@staff_required
@require_http_methods(["GET", "POST"])
def section_create(request, key):
    section = _section_or_404(key)
    if not section.can_create:
        raise Http404("Création impossible dans cette section.")
    form_class = section_form_class(section, creating=True)
    # Valeurs proposées par un lien (ex. « Créer la bannière de la page Coachs ») : seulement à l'affichage.
    initial = {} if request.method == "POST" else {
        name: value for name, value in request.GET.items() if name in (section.create_fields or section.fields or ())
    }
    form = form_class(request.POST or None, request.FILES or None, user=request.user, initial=initial)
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
        images_before = {field.name: image_history.current_name(obj, field.name) for field in _image_fields(section)}
        if form.is_valid():
            with transaction.atomic():
                obj = form.save()
                for name, previous in images_before.items():
                    image_history.record_change(obj, name, previous, request.user)
            changes = diff(before, snapshot(obj, form.fields.keys()))
            changes.update(getattr(form, "display_changes", {}))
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
            forget_modes(obj)
            image_history.forget(obj)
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


# --- Visuels du site : médiathèque ---------------------------------------------------------------


def _asset_cards(forms_by_key=None):
    forms_by_key = forms_by_key or {}
    existing = {asset.key: asset for asset in SiteAsset.objects.prefetch_related("versions__created_by")}
    labels = dict(SiteAsset.Key.choices)
    cards = []
    for slot in media_catalog.SLOTS:
        key = slot.key
        asset = existing.get(key)
        default = slot.default
        original_url = static(default) if default else ""
        versions = list(asset.versions.all()) if asset else []
        current_name = asset.file.name if asset and asset.file else ""
        mode = asset.effective_mode if asset else SiteAsset.default_mode(key)
        undo_name = asset.previous_version.file.name if asset and asset.previous_version_id else ""
        cards.append(
            {
                "key": key,
                "label": labels.get(key, key),
                "help": slot.help,
                "page": slot.page,
                "section": slot.section,
                "asset": asset,
                "is_video": slot.kind == "video",
                "has_mode": not slot.mode_of,
                "url": asset.file.url if current_name else original_url,
                "original_url": original_url,
                "custom": bool(current_name),
                "mode": mode,
                "mono": mode == DisplayMode.MONO,
                "default_mode": SiteAsset.default_mode(key),
                "versions": [
                    {
                        "version": version,
                        "current": version.file.name == current_name,
                        # Le fichier rétabli par « Annuler » ne se supprime pas.
                        "deletable": version.file.name not in (current_name, undo_name),
                    }
                    for version in versions
                ],
                "can_undo": bool(asset and asset.can_undo),
                "form": forms_by_key.get(key) or SiteAssetForm(key=key, initial={"alt": asset.alt if asset else ""}),
            }
        )
    return cards


def _content_groups() -> dict:
    """Images des contenus (événements, espaces, produits…) : combien en ont une, dernières envoyées."""
    groups = {}
    for section_key, field, page, label in media_catalog.CONTENT_IMAGES:
        section = get_section(section_key)
        if section is None:
            continue
        queryset = section.model._default_manager.all()
        with_image = queryset.exclude(**{field: ""}).exclude(**{f"{field}__isnull": True})
        total = queryset.count()
        default_key = media_catalog.content_default_key(section.model._meta.label_lower, field)
        samples = [
            {
                "url": getattr(item, field).url,
                "mono": mode_for(item, field) == DisplayMode.MONO,
                "title": str(item)[:60],
                "link": f"{reverse('backoffice:detail', args=[section_key, item.pk])}#image-{field}",
            }
            for item in with_image.order_by("-pk")[:6]
        ]
        groups.setdefault(page, []).append({
            "label": label,
            "section": section,
            "total": total,
            "with_image": with_image.count(),
            "default_url": asset_url(default_key) if default_key else "",
            "default_key": default_key,
            "samples": samples,
            "url": reverse("backoffice:list", args=[section_key]),
        })
    return groups


def _media_pages(forms_by_key=None) -> list[dict]:
    """La médiathèque, page par page puis section par section."""
    cards = _asset_cards(forms_by_key)
    banners = {banner.page: banner for banner in SiteBanner.objects.all()}
    banner_labels = dict(SiteBanner.Page.choices)
    contents = _content_groups()
    pages = []
    for page in media_catalog.PAGES:
        sections = []
        for card in (item for item in cards if item["page"] == page.key):
            if not sections or sections[-1]["label"] != card["section"]:
                sections.append({"label": card["section"], "cards": []})
            sections[-1]["cards"].append(card)
        page_banners = []
        for banner_key, page_key in media_catalog.BANNER_PAGES.items():
            if page_key != page.key:
                continue
            banner = banners.get(banner_key)
            page_banners.append({
                "label": banner_labels.get(banner_key, banner_key),
                "banner": banner,
                "url": banner.image.url if banner and banner.image else "",
                "mono": bool(banner and mode_for(banner, "image") == DisplayMode.MONO),
                "active": bool(banner and banner.is_active and banner.image),
                "manage": (f"{reverse('backoffice:detail', args=['bannieres', banner.pk])}#image-image" if banner
                           else f"{reverse('backoffice:create', args=['bannieres'])}?page={banner_key}"),
            })
        featured = []
        if page.key == "accueil":
            featured = [
                {
                    "item": item,
                    "url": item.image.url if item.image else "",
                    "mono": mode_for(item, "image") == DisplayMode.MONO,
                    "manage": f"{reverse('backoffice:detail', args=['a-la-une', item.pk])}#image-image",
                }
                for item in FeaturedItem.objects.order_by("position", "-created_at")[:8]
            ]
        page_contents = contents.get(page.key, [])
        count = sum(len(section["cards"]) for section in sections) + len(page_banners) + len(featured) + len(page_contents)
        if not count:
            continue
        pages.append({
            "key": page.key,
            "label": page.label,
            "public_url": reverse(page.url_name) if page.url_name else "",
            "sections": sections,
            "banners": page_banners,
            "featured": featured,
            "contents": page_contents,
            "count": count,
            "custom": sum(1 for section in sections for card in section["cards"] if card["custom"]),
        })
    return pages


def _visual_redirect(key):
    return redirect(f"{reverse('backoffice:visuals')}#visuel-{key}")


def _asset_or_new(key) -> SiteAsset:
    if key not in SiteAsset.Key.values:
        raise Http404("Emplacement inconnu.")
    return SiteAsset.objects.filter(key=key).first() or SiteAsset(key=key)


def _put_online(asset: SiteAsset, version: SiteAssetVersion | None):
    """Met en ligne une version (None : l'original de MITRUN) en gardant de quoi annuler."""
    asset.previous_version = asset.current_version if asset.pk else None
    asset.can_undo = True
    asset.file = version.file.name if version else ""
    if version is not None:
        asset.alt = version.alt
    asset.save()


@staff_required
def visuals(request):
    return render(request, "backoffice/visuals.html", {"pages": _media_pages(), "nav_active": "visuels"})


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
            {"pages": _media_pages({key: form}), "nav_active": "visuels", "focus": key},
            status=400,
        )
    asset = _asset_or_new(key)
    with transaction.atomic():
        if asset.pk is None:
            asset.save()
        # Le nouveau fichier rejoint la médiathèque ; l'ancien n'est jamais supprimé.
        version = SiteAssetVersion.objects.create(
            asset=asset, file=form.cleaned_data["file"], alt=form.cleaned_data["alt"], created_by=request.user
        )
        _put_online(asset, version)
    audit(AuditLog.Action.UPDATE, request=request, target=asset, message=f"Back-office · Visuel remplacé : {asset.get_key_display()}",
          version=version.pk)
    messages.success(request, f"{asset.get_key_display()} mis(e) à jour sur tout le site. L'ancienne version reste dans l'historique.")
    return _visual_redirect(key)


@require_POST
@staff_required
def visual_reset(request, key):
    """Remet l'image d'origine de MITRUN. Les fichiers envoyés restent dans l'historique."""
    asset = get_object_or_404(SiteAsset, key=key)
    label = asset.get_key_display()
    if not asset.file:
        messages.info(request, f"{label} : l'image d'origine est déjà en ligne.")
        return _visual_redirect(key)
    with transaction.atomic():
        _put_online(asset, None)
    audit(AuditLog.Action.UPDATE, request=request, target=asset, message=f"Back-office · Visuel d'origine rétabli : {label}")
    messages.success(request, f"{label} : l'image d'origine de MITRUN est rétablie. Tes fichiers restent dans l'historique.")
    return _visual_redirect(key)


@require_POST
@staff_required
def visual_restore(request, key, version_id):
    """Remet en ligne une version de l'historique."""
    asset = get_object_or_404(SiteAsset, key=key)
    version = get_object_or_404(SiteAssetVersion, pk=version_id, asset=asset)
    label = asset.get_key_display()
    if asset.file and asset.file.name == version.file.name:
        messages.info(request, f"{label} : cette version est déjà en ligne.")
        return _visual_redirect(key)
    with transaction.atomic():
        _put_online(asset, version)
    audit(AuditLog.Action.UPDATE, request=request, target=asset, message=f"Back-office · Version remise en ligne : {label}",
          version=version.pk)
    messages.success(request, f"{label} : la version du {version.created_at:%d/%m/%Y à %H:%M} est de nouveau en ligne.")
    return _visual_redirect(key)


@require_POST
@staff_required
def visual_undo(request, key):
    """Annule le dernier changement (et un second clic le refait)."""
    asset = get_object_or_404(SiteAsset, key=key)
    label = asset.get_key_display()
    if not asset.can_undo:
        messages.info(request, f"{label} : aucun changement à annuler.")
        return _visual_redirect(key)
    with transaction.atomic():
        _put_online(asset, asset.previous_version)
    audit(AuditLog.Action.UPDATE, request=request, target=asset, message=f"Back-office · Changement annulé : {label}")
    shown = "la version précédente" if asset.file else "l'image d'origine"
    messages.success(request, f"{label} : changement annulé, {shown} est de nouveau en ligne.")
    return _visual_redirect(key)


@require_POST
@staff_required
def visual_mode(request, key):
    """Couleur ou noir et blanc pour un visuel du site (le fichier n'est jamais modifié)."""
    asset = _asset_or_new(key)
    form = DisplayModeForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choisis « Couleur » ou « Noir et blanc ».")
        return _visual_redirect(key)
    mode = form.cleaned_data["mode"]
    label = asset.get_key_display()
    shown = str(DisplayMode(mode).label).lower()
    if asset.pk and asset.effective_mode == mode:
        messages.info(request, f"{label} : déjà affiché(e) en {shown}.")
        return _visual_redirect(key)
    before = asset.effective_mode
    asset.display_mode = mode
    asset.save()
    audit(AuditLog.Action.UPDATE, request=request, target=asset, message=f"Back-office · Mode d'affichage : {label}",
          changes={"display_mode": [str(DisplayMode(before).label), str(DisplayMode(mode).label)]})
    messages.success(request, f"{label} : affiché(e) en {shown} sur tout le site.")
    return _visual_redirect(key)


@require_POST
@staff_required
def visual_version_delete(request, key, version_id):
    """Supprime définitivement un fichier de l'historique d'un visuel (jamais celui en ligne ni celui d'« Annuler »)."""
    asset = get_object_or_404(SiteAsset, key=key)
    version = get_object_or_404(SiteAssetVersion, pk=version_id, asset=asset)
    label = asset.get_key_display()
    in_use = {asset.file.name if asset.file else "", asset.previous_version.file.name if asset.previous_version_id else ""}
    if version.file.name in in_use:
        messages.error(request, f"{label} : cette version est en ligne ou rétablie par « Annuler » ; elle ne se supprime pas.")
        return _visual_redirect(key)
    name = version.file.name
    with transaction.atomic():
        version.delete()
    if not SiteAssetVersion.objects.filter(file=name).exists():
        default_storage.delete(name)
    audit(AuditLog.Action.DELETE, request=request, target=asset, message=f"Back-office · Version supprimée : {label}", removed=name)
    messages.success(request, f"{label} : version supprimée de l'historique.")
    return _visual_redirect(key)
