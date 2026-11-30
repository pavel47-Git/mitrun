"""
Navigation du site.

Chaque lien est déclaré par le nom de sa route. Tant qu'une application n'est
pas encore installée, sa route n'existe pas : le lien s'affiche alors comme
indisponible au lieu de provoquer une erreur. Les liens s'activent d'eux-mêmes
à mesure que les applications sont ajoutées.
"""

from django.urls import NoReverseMatch, reverse

MAIN_NAV = (
    ("Accueil", "core:home"),
    ("Coachs", "profiles:coach_list"),
    ("Espaces", "facilities:list"),
    ("Boutique", "marketplace:product_list"),
    ("Communautés", "communities:list"),
    ("Publications", "posts:feed"),
)

FOOTER_LINKS = (
    ("Découvrir Mitrun", "core:about"),
    ("Conditions générales", "core:terms"),
    ("Conditions professionnelles", "core:pro_terms"),
    ("Vérifier un reçu", "finance:receipt_lookup"),
)


def optional_reverse(name: str, *args, **kwargs) -> str | None:
    try:
        return reverse(name, args=args or None, kwargs=kwargs or None)
    except NoReverseMatch:
        return None


def _is_active(path: str, url: str) -> bool:
    if url == "/":
        return path == "/"
    return path == url or path.startswith(url)


def build_links(entries, path: str = "") -> list[dict]:
    links = []
    for label, name in entries:
        url = optional_reverse(name)
        links.append(
            {
                "label": label,
                "name": name,
                "url": url,
                "active": bool(url) and _is_active(path, url),
            }
        )
    return links
