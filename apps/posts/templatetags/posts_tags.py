import re

from django import template
from django.urls import reverse
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

MENTION = re.compile(r"(?<![\w@])@([A-Za-z0-9_.+-]{2,150})")
URL = re.compile(r"(https?://[^\s<]+[^\s<.,;:!?)\]'\"])")


@register.filter
def rich_text(value: str):
    """Texte échappé, avec @mentions et liens cliquables, retours à la ligne conservés."""
    text = escape(value or "")

    def mention(match):
        username = match.group(1)
        return f'<a class="mention" href="{reverse("profiles:detail", args=[username])}">@{username}</a>'

    text = URL.sub(lambda m: f'<a class="link" href="{m.group(1)}" rel="nofollow noopener ugc" target="_blank">{m.group(1)}</a>', text)
    text = MENTION.sub(mention, text)
    return mark_safe(text.replace("\n", "<br>"))


@register.filter
def since(moment):
    """« à l'instant », « 5 min », « 3 h », « 2 j », puis la date."""
    from django.utils import timezone
    from django.utils.formats import date_format

    seconds = (timezone.now() - moment).total_seconds()
    if seconds < 60:
        return "à l'instant"
    if seconds < 3600:
        return f"{int(seconds // 60)} min"
    if seconds < 86400:
        return f"{int(seconds // 3600)} h"
    if seconds < 7 * 86400:
        return f"{int(seconds // 86400)} j"
    return date_format(timezone.localtime(moment), "j M Y")
