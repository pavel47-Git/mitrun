"""
Mise en forme des valeurs dans les listes et les fiches du back-office.
Tout passe par format_html : aucune donnée de membre n'est insérée sans échappement.
"""

import json
from datetime import date, datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import models
from django.db.models.fields.files import FieldFile
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from apps.core.assets import mono_class
from apps.core.templatetags.mitrun_tags import xaf

User = get_user_model()

POSITIVE = {
    "approved", "active", "paid", "succeeded", "confirmed", "published", "delivered", "actioned",
    "available", "completed", "public",
}
WAITING = {"pending", "awaiting_payment", "open", "draft", "shipped", "private"}
NEGATIVE = {"rejected", "cancelled", "failed", "refunded", "refused", "expired", "exhausted"}
EMPTY = mark_safe('<span class="bo-empty" aria-label="vide">—</span>')
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg")
VIDEO_EXTENSIONS = (".mp4", ".webm", ".mov")


def tone(value) -> str:
    value = str(value)
    if value in POSITIVE:
        return "verified"
    if value in WAITING:
        return "booked"
    if value in NEGATIVE:
        return "danger"
    return "neutral"


def member_link(user):
    if user is None:
        return EMPTY
    return format_html(
        '<a class="bo-user" href="{}">@{}</a>', reverse("backoffice:detail", args=["membres", user.pk]), user.username
    )


def _choice_label(obj, accessor: str, value) -> str:
    if isinstance(accessor, str) and "." not in accessor:
        getter = getattr(obj, f"get_{accessor}_display", None)
        if getter:
            return getter()
    return str(value)


def _file(value: FieldFile, *, large: bool = False):
    if not value:
        return EMPTY
    name = value.name.lower()
    css = "bo-thumb bo-thumb--lg" if large else "bo-thumb"
    if name.endswith(IMAGE_EXTENSIONS):
        # Même rendu que sur le site : noir et blanc si l'équipe l'a choisi.
        css = f"{css} {mono_class(value)}".strip()
        return format_html('<img class="{}" src="{}" alt="" loading="lazy">', css, value.url)
    if name.endswith(VIDEO_EXTENSIONS) and large:
        return format_html('<video class="{}" src="{}" controls muted playsinline preload="metadata"></video>', css, value.url)
    return format_html('<a class="link" href="{}" target="_blank" rel="noopener">{}</a>', value.url, value.name.rsplit("/", 1)[-1])


def _when(value, with_time: bool):
    if value is None:
        return EMPTY
    if isinstance(value, datetime):
        local = timezone.localtime(value) if timezone.is_aware(value) else value
        text = local.strftime("%d/%m/%Y %H:%M" if with_time else "%d/%m/%Y")
        return format_html('<time datetime="{}">{}</time>', local.isoformat(), text)
    if isinstance(value, date):
        return format_html('<time datetime="{}">{}</time>', value.isoformat(), value.strftime("%d/%m/%Y"))
    return str(value)


def render_value(value, kind: str = "text", *, obj=None, accessor=None, large: bool = False):
    if kind == "user" or isinstance(value, User):
        return member_link(value)
    if value is None or value == "":
        return EMPTY
    if kind == "money":
        return format_html('<span class="bo-money">{}</span>', xaf(value))
    if kind == "bool" or isinstance(value, bool):
        return format_html(
            '<span class="bo-bool bo-bool--{}">{}</span>', "yes" if value else "no", "Oui" if value else "Non"
        )
    if kind == "status":
        return format_html('<span class="badge badge--{}">{}</span>', tone(value), _choice_label(obj, accessor, value))
    if kind in ("date", "datetime") or isinstance(value, (datetime, date)):
        return _when(value, with_time=kind != "date")
    if kind == "image" or isinstance(value, FieldFile):
        return _file(value, large=large)
    if kind == "number":
        return format_html('<span class="bo-number">{}</span>', value)
    if kind == "code":
        return format_html("<code>{}</code>", value)
    if isinstance(value, (dict, list)):
        return format_html('<pre class="bo-json">{}</pre>', json.dumps(value, ensure_ascii=False, indent=2))
    if isinstance(value, Decimal):
        return str(value.normalize()) if value == value.to_integral() else str(value)
    return str(value)


def render_cell(column, obj, *, plain: bool = False):
    """`plain` : cellule déjà placée dans un lien (pas de lien imbriqué)."""
    value = column.value(obj)
    if plain and isinstance(value, User):
        return format_html("@{}", value.username)
    return render_value(value, column.kind, obj=obj, accessor=column.accessor)


def field_rows(obj, names=None) -> list[dict]:
    """Lignes « libellé / valeur » de la fiche d'un élément."""
    rows = []
    meta = obj._meta
    if names is None:
        names = [
            f.name for f in meta.concrete_fields
            if f.name not in ("password",) and not f.name.endswith("_ptr")
        ]
    for name in names:
        try:
            field = meta.get_field(name)
        except Exception:  # noqa: BLE001
            continue
        if not field.concrete or field.many_to_many:
            continue
        label = str(field.verbose_name)
        label = label[:1].upper() + label[1:]
        value = getattr(obj, name, None)
        if field.choices and value not in (None, ""):
            rendered = format_html('<span class="badge badge--{}">{}</span>', tone(value), getattr(obj, f"get_{name}_display")())
        elif isinstance(field, (models.ForeignKey, models.OneToOneField)):
            rendered = member_link(value) if field.related_model is User else (str(value) if value is not None else EMPTY)
        elif isinstance(field, models.FileField):
            rendered = _file(value, large=True)
        elif isinstance(field, models.JSONField):
            rendered = render_value(value or None)
        elif isinstance(field, models.TextField) and value:
            rendered = format_html('<span class="bo-text">{}</span>', value)
        else:
            rendered = render_value(value, "datetime" if isinstance(field, models.DateTimeField) else "text")
        rows.append({"name": name, "label": label, "value": rendered, "wide": isinstance(field, (models.TextField, models.JSONField))})
    return rows
