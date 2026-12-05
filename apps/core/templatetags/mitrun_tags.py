from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from ..icons import ICONS
from ..navigation import optional_reverse

register = template.Library()

# Espace insécable (l'espace fine est quasi invisible avec la police Archivo).
NARROW_NBSP = " "


@register.simple_tag
def optional_url(name, *args, fallback=""):
    """
    Comme {% url %}, mais renvoie ``fallback`` si la route n'existe pas
    encore (application pas encore installée).
    Usage : {% optional_url "accounts:login" as login_url %}
    """
    return optional_reverse(name, *args) or fallback


@register.simple_tag
def icon(name, size=20, css_class="", label=""):
    paths = ICONS.get(name)
    if paths is None:
        return ""
    classes = f"icon icon--{name} {css_class}".strip()
    if label:
        accessibility = format_html('role="img" aria-label="{}"', label)
    else:
        accessibility = mark_safe('aria-hidden="true" focusable="false"')
    return format_html(
        '<svg class="{}" width="{}" height="{}" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
        'stroke-linejoin="round" {}>{}</svg>',
        classes,
        int(size),
        int(size),
        accessibility,
        mark_safe(paths),
    )


def _to_decimal(value) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


@register.filter
def amount(value):
    """12500 -> « 12 500 » (arrondi à l'unité, espaces fines)."""
    number = _to_decimal(value)
    if number is None:
        return ""
    rounded = int(number.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return f"{rounded:,}".replace(",", NARROW_NBSP)


@register.filter
def xaf(value):
    """12500 -> « 12 500 XAF »."""
    formatted = amount(value)
    return f"{formatted}{NARROW_NBSP}XAF" if formatted else ""


@register.inclusion_tag("partials/_honeypot.html")
def honeypot(form):
    return {"field": form.honeypot_field}


@register.inclusion_tag("partials/_field.html")
def field(bound_field, css_class=""):
    """Affiche un champ de formulaire complet : libellé, saisie, aide, erreurs."""
    return {"field": bound_field, "css_class": css_class}


STAR_PATH = "m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9z"


@register.simple_tag
def stars(value, size=16):
    """Cinq étoiles, remplies selon la note (arrondie à l'entier le plus proche)."""
    try:
        filled = int(Decimal(str(value or 0)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        filled = 0
    filled = max(0, min(5, filled))
    parts = []
    for index in range(5):
        css = "star is-on" if index < filled else "star"
        parts.append(
            format_html(
                '<svg class="{}" width="{}" height="{}" viewBox="0 0 24 24" aria-hidden="true"><path d="{}"/></svg>',
                css, int(size), int(size), STAR_PATH,
            )
        )
    label = f"{filled} sur 5"
    return format_html('<span class="stars" role="img" aria-label="{}">{}</span>', label, mark_safe("".join(parts)))


@register.simple_tag
def site_asset(key, fallback=""):
    """URL d'un visuel du site (back-office), sinon l'image statique de secours.
    Usage : {% site_asset "home_visual" "img/photos/athlete.jpg" as visual %}"""
    from apps.core.assets import asset_url

    return asset_url(key, fallback)


@register.simple_tag
def site_asset_mono(key):
    """Classe « photo-mono » si le visuel du site est affiché en noir et blanc, sinon rien.
    Usage : <img class="… {% site_asset_mono 'home_visual' %}" …>"""
    from apps.core.assets import MONO_CLASS, asset_mode
    from apps.core.models import DisplayMode

    return MONO_CLASS if asset_mode(key) == DisplayMode.MONO else ""


@register.filter
def mono(image, default=None):
    """
    Classe « photo-mono » si l'équipe affiche cette image en noir et blanc (back-office),
    sinon rien. Le fichier n'est jamais modifié. `default` : rendu quand rien n'a été choisi
    (sinon DISPLAY_DEFAULTS du modèle, sinon la couleur).
    Usage : <img class="… {{ event.cover|mono }}" …>   ou   {{ community.photo|mono:"mono" }}
    """
    from apps.core.assets import mono_class

    if not image:
        return ""
    return mono_class(image, default)


LOGO_STATIC = "img/logo-mitrun.png"
LOGO_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}


@register.simple_tag
def logo_data_uri():
    """
    Logo intégré dans la page (data:…), pour les fichiers téléchargés comme le reçu
    autonome : il s'affiche même hors connexion. Logo envoyé dans le back-office,
    sinon le logo fourni avec MITRUN.
    """
    import base64
    from pathlib import Path

    from django.contrib.staticfiles import finders

    from apps.core.models import SiteAsset

    content, suffix = None, ".png"
    asset = SiteAsset.objects.filter(key=SiteAsset.Key.LOGO).first()
    if asset is not None and asset.file:
        try:
            with asset.file.open("rb") as handle:
                content = handle.read()
            suffix = Path(asset.file.name).suffix.lower()
        except OSError:
            content = None
    if content is None or suffix not in LOGO_TYPES:
        path = finders.find(LOGO_STATIC)
        if not path:
            return ""
        content, suffix = Path(path).read_bytes(), ".png"
    return f"data:{LOGO_TYPES[suffix]};base64,{base64.b64encode(content).decode('ascii')}"


@register.simple_tag
def site_banner(page):
    """Bannière d'une page de liste, ou None. Usage : {% site_banner "coachs" as banner %}"""
    from apps.core.assets import banner

    return banner(page)


OG_DEFAULT_TITLE = "MITRUN · Creative sport ecosystem"
OG_DEFAULT_DESCRIPTION = (
    "Coachs, espaces sportifs, boutique, communautés et événements : "
    "MITRUN réunit tout le sport camerounais sur une seule plateforme."
)
OG_DEFAULT_IMAGE = "img/og-default.jpg"


@register.inclusion_tag("partials/_og.html", takes_context=True)
def og_tags(context, title="", description="", image=None, kind="website"):
    """
    Aperçu d'un lien partagé (WhatsApp, Facebook, LinkedIn, X) : balises Open Graph
    avec adresses absolues. image : fichier (photo, bannière) ou adresse ; à défaut,
    le visuel MITRUN fourni avec le site.
    Usage : {% block og %}{% og_tags title=event.title description=… image=event.cover %}{% endblock %}
    """
    from django.templatetags.static import static
    from django.utils.html import strip_tags

    request = context.get("request")

    def absolute(url: str) -> str:
        return request.build_absolute_uri(url) if request is not None and url else url

    image_url, is_default = "", False
    if image and hasattr(image, "url"):
        try:
            image_url = image.url
        except ValueError:
            image_url = ""
    elif isinstance(image, str):
        image_url = image
    if not image_url:
        from apps.core.assets import asset_url, has_asset

        image_url, is_default = asset_url("og_image", OG_DEFAULT_IMAGE), not has_asset("og_image")
    text = " ".join(strip_tags(str(description or OG_DEFAULT_DESCRIPTION)).split())
    return {
        "title": " ".join(str(title or OG_DEFAULT_TITLE).split())[:110],
        "description": text[:200] + ("…" if len(text) > 200 else ""),
        "image": absolute(image_url),
        "image_is_default": is_default,
        "url": absolute(request.path) if request is not None else "",
        "kind": kind,
    }


@register.simple_tag(takes_context=True)
def js_importmap(context):
    """
    Carte d'import des modules JavaScript, en développement : chaque module (./modules/…)
    est chargé à son adresse datée (?v=…), comme les CSS. Sans elle, le navigateur garde
    l'ancienne version d'un module modifié (par exemple le recadrage des photos).
    Rien n'est produit en production, où les fichiers ne changent qu'au déploiement.
    """
    import json
    from pathlib import Path

    from django.conf import settings
    from django.templatetags.static import static

    if not settings.DEBUG:
        return ""
    imports = {}
    for folder in settings.STATICFILES_DIRS:
        base = Path(folder)
        for path in sorted((base / "js").rglob("*.js")):
            name = path.relative_to(base).as_posix()
            versioned = static(name)
            plain = versioned.split("?", 1)[0]
            if versioned != plain:
                imports[plain] = versioned
    if not imports:
        return ""
    nonce = context.get("csp_nonce", "")
    payload = json.dumps({"imports": imports}, ensure_ascii=False)
    return format_html('<script type="importmap" nonce="{}">{}</script>', nonce, mark_safe(payload))
