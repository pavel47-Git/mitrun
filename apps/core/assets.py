"""
Visuels du site et bannières de page, modifiables sans code. Lus une fois puis
gardés en cache ; le cache est vidé à chaque modification (signaux ci-dessous).
"""

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.templatetags.static import static

from .models import SiteAsset, SiteBanner

ASSETS_KEY = "site:assets"
BANNERS_KEY = "site:banners"
TIMEOUT = 3600


def _assets() -> dict:
    assets = cache.get(ASSETS_KEY)
    if assets is None:
        assets = {item.key: {"url": item.file.url, "alt": item.alt} for item in SiteAsset.objects.all() if item.file}
        cache.set(ASSETS_KEY, assets, TIMEOUT)
    return assets


def asset_url(key: str, fallback: str = "") -> str:
    """URL du visuel envoyé dans le back-office, sinon l'image statique de secours."""
    item = _assets().get(key)
    if item:
        return item["url"]
    return static(fallback) if fallback else ""


def has_asset(key: str) -> bool:
    return key in _assets()


def banner(page: str):
    banners = cache.get(BANNERS_KEY)
    if banners is None:
        banners = {
            item.page: {"url": item.image.url, "title": item.title, "text": item.text}
            for item in SiteBanner.objects.filter(is_active=True)
            if item.image
        }
        cache.set(BANNERS_KEY, banners, TIMEOUT)
    return banners.get(page)


@receiver([post_save, post_delete], sender=SiteAsset, dispatch_uid="site_assets_cache")
def _clear_assets(**kwargs):
    cache.delete(ASSETS_KEY)


@receiver([post_save, post_delete], sender=SiteBanner, dispatch_uid="site_banners_cache")
def _clear_banners(**kwargs):
    cache.delete(BANNERS_KEY)
