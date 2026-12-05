"""
Visuels du site, bannières de page et modes d'affichage des images, modifiables
sans code. Lus une fois puis gardés en cache ; le cache est vidé à chaque
modification (signaux ci-dessous).

Mode d'affichage : « Couleur » ou « Noir et blanc ». Le fichier envoyé n'est
jamais modifié ; le noir et blanc est un filtre CSS (classe « photo-mono »)
posé sur l'image partout où elle apparaît.
"""

from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.templatetags.static import static

from .models import DisplayMode, ImageDisplay, SiteAsset, SiteBanner

ASSETS_KEY = "site:assets"
BANNERS_KEY = "site:banners"
MODES_KEY = "site:image-modes"
TIMEOUT = 3600
MONO_CLASS = "photo-mono"


def _assets() -> dict:
    assets = cache.get(ASSETS_KEY)
    if assets is None:
        assets = {
            item.key: {"url": item.file.url if item.file else "", "alt": item.alt, "mode": item.effective_mode}
            for item in SiteAsset.objects.all()
        }
        cache.set(ASSETS_KEY, assets, TIMEOUT)
    return assets


def asset_url(key: str, fallback: str = "") -> str:
    """URL du visuel envoyé dans le back-office, sinon l'image d'origine (catalogue) ou `fallback`."""
    from .media_catalog import default_static

    item = _assets().get(key)
    if item and item["url"]:
        return item["url"]
    fallback = fallback or default_static(key)
    return static(fallback) if fallback else ""


def has_asset(key: str) -> bool:
    item = _assets().get(key)
    return bool(item and item["url"])


def asset_mode(key: str) -> str:
    """Mode d'affichage d'un visuel du site : choix de l'équipe, sinon celui prévu par MITRUN."""
    item = _assets().get(key)
    return item["mode"] if item else SiteAsset.default_mode(key)


# --- Modes d'affichage des images des éléments (coachs, événements, produits…) ------------------


def image_key(label: str, pk, field_name: str) -> str:
    return f"{label}:{pk}:{field_name}"


def _modes() -> dict:
    modes = cache.get(MODES_KEY)
    if modes is None:
        modes = {
            image_key(f"{row.content_type.app_label}.{row.content_type.model}", row.object_id, row.field_name): row.mode
            for row in ImageDisplay.objects.select_related("content_type")
        }
        cache.set(MODES_KEY, modes, TIMEOUT)
    return modes


def default_mode(instance, field_name: str) -> str:
    """Rendu prévu quand l'équipe n'a rien choisi : DISPLAY_DEFAULTS du modèle, sinon la couleur."""
    return getattr(type(instance), "DISPLAY_DEFAULTS", {}).get(field_name, DisplayMode.COLOR)


def mode_for(instance, field_name: str, default: str | None = None) -> str:
    """Mode choisi pour l'image `field_name` de `instance`, sinon `default` (ou le défaut du modèle)."""
    if default is None:
        default = default_mode(instance, field_name)
    if instance is None or getattr(instance, "pk", None) is None:
        return default
    return _modes().get(image_key(instance._meta.label_lower, instance.pk, field_name), default)


def file_mode(value, default: str | None = None) -> str:
    """Mode d'une image à partir du fichier lui-même (event.cover, profile.avatar…)."""
    instance = getattr(value, "instance", None)
    field = getattr(value, "field", None)
    if instance is None or field is None:
        return default or DisplayMode.COLOR
    if isinstance(instance, SiteAsset):
        return instance.effective_mode
    return mode_for(instance, field.name, default)


def mono_class(value, default: str | None = None) -> str:
    return MONO_CLASS if file_mode(value, default) == DisplayMode.MONO else ""


def set_mode(instance, field_name: str, mode: str, user=None) -> bool:
    """Enregistre le mode d'une image. Renvoie True si le mode a changé."""
    if mode not in DisplayMode.values:
        raise ValueError(f"Mode inconnu : {mode}")
    content_type = ContentType.objects.get_for_model(instance, for_concrete_model=False)
    row = ImageDisplay.objects.filter(content_type=content_type, object_id=instance.pk, field_name=field_name).first()
    if row is not None and row.mode == mode:
        return False
    if row is None:
        row = ImageDisplay(content_type=content_type, object_id=instance.pk, field_name=field_name)
    row.mode = mode
    row.updated_by = user if getattr(user, "is_authenticated", False) else None
    row.save()
    return True


def forget_modes(instance) -> None:
    """Efface les modes d'un élément supprimé (son numéro ne doit rien transmettre)."""
    content_type = ContentType.objects.get_for_model(instance, for_concrete_model=False)
    ImageDisplay.objects.filter(content_type=content_type, object_id=instance.pk).delete()


# --- Bannières des pages -------------------------------------------------------------------------


def banner(page: str):
    banners = cache.get(BANNERS_KEY)
    if banners is None:
        banners = {
            item.page: {"url": item.image.url, "title": item.title, "text": item.text, "pk": item.pk}
            for item in SiteBanner.objects.filter(is_active=True)
            if item.image
        }
        cache.set(BANNERS_KEY, banners, TIMEOUT)
    item = banners.get(page)
    if item is None:
        return None
    mode = _modes().get(image_key(SiteBanner._meta.label_lower, item.get("pk"), "image"), DisplayMode.COLOR)
    return {**item, "mono": mode == DisplayMode.MONO}


@receiver([post_save, post_delete], sender=SiteAsset, dispatch_uid="site_assets_cache")
def _clear_assets(**kwargs):
    cache.delete(ASSETS_KEY)


@receiver([post_save, post_delete], sender=SiteBanner, dispatch_uid="site_banners_cache")
def _clear_banners(**kwargs):
    cache.delete(BANNERS_KEY)


@receiver([post_save, post_delete], sender=ImageDisplay, dispatch_uid="image_modes_cache")
def _clear_modes(**kwargs):
    cache.delete(MODES_KEY)
