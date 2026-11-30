from datetime import timedelta

from django import template
from django.utils import timezone
from django.utils.formats import date_format

register = template.Library()


@register.filter
def day_label(moment) -> str:
    """Séparateur de jour : « Aujourd'hui », « Hier », puis « lundi 24 novembre »."""
    local = timezone.localtime(moment).date()
    today = timezone.localdate()
    if local == today:
        return "Aujourd'hui"
    if local == today - timedelta(days=1):
        return "Hier"
    if local.year == today.year:
        return date_format(local, "l j F")
    return date_format(local, "j F Y")


@register.filter
def short_time(moment) -> str:
    """Heure d'un message ; pour la liste des discussions, « Hier » ou la date au-delà d'aujourd'hui."""
    if moment is None:
        return ""
    local = timezone.localtime(moment)
    today = timezone.localdate()
    if local.date() == today:
        return local.strftime("%H:%M")
    if local.date() == today - timedelta(days=1):
        return "Hier"
    return date_format(local, "d/m/y")


@register.filter
def filesize_fr(size) -> str:
    size = int(size or 0)
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} Mo".replace(".", ",")
    return f"{max(1, round(size / 1024))} Ko"


@register.filter
def clock(seconds) -> str:
    seconds = int(seconds or 0)
    return f"{seconds // 60}:{seconds % 60:02d}"


@register.simple_tag
def is_read(message, read_upto) -> bool:
    return bool(read_upto and message.created_at <= read_upto)
