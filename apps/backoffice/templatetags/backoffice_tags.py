"""Menu latéral du back-office (sections groupées et compteurs « À traiter »)."""

from django import template
from django.urls import reverse

from ..overview import todo_counts
from ..registry import grouped_sections

register = template.Library()

# Section -> compteur « À traiter » affiché en pastille dans le menu.
SECTION_BADGES = {"demandes-pro": "pro", "badges-verifie": "badges", "signalements": "reports", "messages-contact": "contact"}


@register.simple_tag
def backoffice_nav(active=""):
    counts = todo_counts()
    pages = [
        {"key": "dashboard", "label": "Vue d'ensemble", "icon": "home", "url": reverse("backoffice:dashboard")},
        {"key": "pilotage", "label": "Pilotage", "icon": "chart", "url": reverse("backoffice:pilotage")},
        {"key": "moderation", "label": "Modération", "icon": "flag", "url": reverse("backoffice:moderation"),
         "count": counts["reports"]},
        {"key": "certifications", "label": "Certifications Vérifié", "icon": "verified",
         "url": reverse("finance:certifications"), "count": counts["badges"]},
        {"key": "settings", "label": "Paramètres économiques", "icon": "settings", "url": reverse("backoffice:settings")},
    ]
    groups = []
    for group, sections in grouped_sections():
        items = []
        for section in sections:
            url = reverse(section.page_url) if section.page_url else reverse("backoffice:list", args=[section.key])
            items.append(
                {
                    "key": section.key,
                    "label": section.label,
                    "icon": section.icon,
                    "url": url,
                    "count": counts.get(SECTION_BADGES.get(section.key, ""), 0),
                }
            )
        groups.append({"label": group.label, "icon": group.icon, "items": items,
                       "open": any(item["key"] == active for item in items)})
    return {"pages": pages, "groups": groups, "active": active, "todo_total": sum(counts.values())}
