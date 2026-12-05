"""Menu latéral du back-office (sections groupées et compteurs « À traiter »)."""

from django import template
from django.urls import reverse

from ..overview import todo_counts
from ..registry import grouped_sections

register = template.Library()

# Section -> compteur « À traiter » affiché en pastille dans le menu.
SECTION_BADGES = {"demandes-pro": "pro", "badges-verifie": "badges", "signalements": "reports", "messages-contact": "contact"}


# Rubrique du menu -> page de statistiques de la rubrique (en tête de la rubrique).
STATS_BY_GROUP = {
    "membres": "utilisateurs",
    "contenus": "communaute",
    "evenements": "evenements",
    "coachs": "coachs",
    "espaces": "espaces",
    "boutique": "boutique",
    "argent": "finances",
}


def _group_pages(group_key: str, counts: dict) -> tuple[list, list]:
    """Pages dédiées d'une rubrique : (avant les sections, après les sections)."""
    before, after = [], []
    if group_key in STATS_BY_GROUP:
        domain = STATS_BY_GROUP[group_key]
        before.append({"key": f"stats-{domain}", "label": "Statistiques", "icon": "chart",
                       "url": reverse("backoffice:stats", args=[domain])})
    if group_key == "contenus":
        before.append({"key": "moderation", "label": "Modération", "icon": "flag",
                       "url": reverse("backoffice:moderation"), "count": counts["reports"]})
    if group_key == "argent":
        after.append({"key": "certifications", "label": "Certifications Vérifié", "icon": "verified",
                      "url": reverse("finance:certifications"), "count": counts["badges"]})
        after.append({"key": "settings", "label": "Paramètres économiques", "icon": "settings",
                      "url": reverse("backoffice:settings")})
    if group_key == "rapports":
        before.append({"key": "statistiques", "label": "Vue d'ensemble des statistiques", "icon": "chart",
                       "url": reverse("backoffice:stats_index")})
        before.append({"key": "pilotage", "label": "Pilotage jour par jour", "icon": "chart",
                       "url": reverse("backoffice:pilotage")})
    return before, after


@register.simple_tag
def backoffice_nav(active=""):
    counts = todo_counts()
    pages = [
        {"key": "dashboard", "label": "Tableau de bord général", "icon": "home", "url": reverse("backoffice:dashboard")},
    ]
    groups = []
    for group, sections in grouped_sections():
        before, after = _group_pages(group.key, counts)
        items = list(before)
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
        items.extend(after)
        groups.append({"label": group.label, "icon": group.icon, "items": items,
                       "open": any(item["key"] == active for item in items)})
    return {"pages": pages, "groups": groups, "active": active, "todo_total": sum(counts.values())}


@register.filter
def display_for(form, image_name):
    """Champ « Mode d'affichage » lié à un champ image du formulaire, ou None."""
    getter = getattr(form, "display_field_for", None)
    return getter(image_name) if getter else None


@register.filter
def is_display_field(form, name):
    return name in getattr(form, "display_fields", {})
