"""
Catalogue de toutes les images du site, classées par page et par section.

- Images fixes des gabarits (logo, visuel de l'accueil, photo du pied de page…) :
  un emplacement SiteAsset chacune, avec l'image d'origine fournie avec MITRUN.
  Sans fichier envoyé depuis la médiathèque, le site affiche cet original.
- Images des contenus (couverture d'un événement, photo d'un produit…) : l'image
  par défaut affichée quand l'élément n'a pas d'image (jamais de trou).

Les gabarits n'ont plus à connaître le chemin de l'original : {% site_asset "clé" %}
le trouve ici.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    key: str
    label: str
    url_name: str = ""  # page publique, pour « Voir sur le site »


@dataclass(frozen=True)
class Slot:
    key: str
    page: str
    section: str
    default: str  # chemin statique de l'original (vide : pas d'original, ex. vidéo)
    help: str
    kind: str = "image"  # image ou video
    mode_of: str = ""  # suit le mode d'affichage d'un autre emplacement


PAGES = (
    Page("global", "Toutes les pages"),
    Page("accueil", "Accueil", "core:home"),
    Page("connexion", "Connexion et inscription"),
    Page("a-propos", "À propos", "core:about"),
    Page("espace-membre", "Espace personnel et profils"),
    Page("coachs", "Coachs", "profiles:coach_list"),
    Page("espaces", "Espaces sportifs", "facilities:list"),
    Page("evenements", "Événements", "events:list"),
    Page("boutique", "Boutique", "marketplace:product_list"),
    Page("communautes", "Communautés", "communities:list"),
    Page("publications", "Publications", "posts:feed"),
)
PAGE_LABELS = {page.key: page.label for page in PAGES}

SLOTS = (
    Slot("logo", "global", "En-tête, pied de page, fenêtres et reçus", "img/logo-mitrun.png",
         "Dans la pastille ronde de l'en-tête, du pied de page, des fenêtres et des reçus. PNG à fond transparent conseillé."),
    Slot("footer_photo", "global", "Pied de page", "img/photos/pompes.jpg",
         "Photo de la carte « Rejoindre » du pied de page, sur toutes les pages."),
    Slot("og_image", "global", "Partage des liens", "img/og-default.jpg",
         "Aperçu affiché quand un lien MITRUN est partagé (WhatsApp, Facebook, LinkedIn, X). Format 1200 × 630 conseillé."),
    Slot("home_visual", "accueil", "Bannière principale", "img/photos/athlete.jpg", "Grand visuel en tête de l'accueil."),
    Slot("home_avatar_1", "accueil", "Bannière principale · pastilles de la communauté", "img/photos/footballeur.jpg",
         "Première pastille ronde sous le titre de l'accueil."),
    Slot("home_avatar_2", "accueil", "Bannière principale · pastilles de la communauté", "img/photos/coach.jpg",
         "Deuxième pastille ronde sous le titre de l'accueil."),
    Slot("home_avatar_3", "accueil", "Bannière principale · pastilles de la communauté", "img/photos/pompes.jpg",
         "Troisième pastille ronde sous le titre de l'accueil."),
    Slot("booster_video", "accueil", "Présentation du Booster", "",
         "Fond animé de la carte Booster : une vidéo courte et légère (150 Ko visés).", kind="video"),
    Slot("booster_poster", "accueil", "Présentation du Booster", "img/photos/athlete.jpg",
         "Image affichée avant le chargement de la vidéo Booster.", mode_of="booster_video"),
    Slot("auth_image", "connexion", "Fenêtres de connexion et d'inscription", "img/photos/auth.jpg",
         "À gauche des fenêtres de connexion et d'inscription (portrait)."),
    Slot("about_photo", "a-propos", "Illustration de la page", "img/photos/communaute.jpg", "Photo de la page « Découvrir Mitrun »."),
    Slot("dashboard_cover", "espace-membre", "Bandeau de l'espace personnel", "img/photos/piste.jpg",
         "Fond du bandeau en tête de « Mon espace »."),
    Slot("default_profile_cover", "espace-membre", "Profils sans bannière", "img/photos/piste.jpg",
         "Bannière d'un profil public quand le membre n'en a pas choisi."),
    Slot("default_member_photo", "espace-membre", "Cartes des membres", "img/photos/communaute.jpg",
         "Image des cartes de l'annuaire quand le membre n'a ni photo ni bannière."),
    Slot("default_coach", "coachs", "Cartes des coachs", "img/photos/coach.jpg",
         "Fond d'une carte coach quand le coach n'a pas de bannière."),
    Slot("pro_apply", "coachs", "Devenir pro", "img/photos/coach.jpg", "Illustration de la fenêtre « Devenir pro »."),
    Slot("default_offer", "coachs", "Offres de coaching", "img/photos/pompes.jpg",
         "Image d'une offre de coach sans photo."),
    Slot("default_facility", "espaces", "Espaces et offres des espaces", "img/photos/espace.jpg",
         "Quand un espace (ou une offre d'espace) n'a pas de photo de couverture."),
    Slot("default_event", "evenements", "Événements sans photo", "img/photos/evenement.jpg",
         "Quand un événement n'a pas de photo de couverture."),
    Slot("shop_hero", "boutique", "Bannière de la boutique", "img/photos/boutique.jpg",
         "Bandeau en tête de la boutique, quand aucune bannière de page « Boutique » n'est en ligne."),
)
SLOT_BY_KEY = {slot.key: slot for slot in SLOTS}

# Bannière de page (SiteBanner.page) -> page du catalogue.
BANNER_PAGES = {
    "coachs": "coachs",
    "espaces": "espaces",
    "boutique": "boutique",
    "communautes": "communautes",
    "evenements": "evenements",
    "publications": "publications",
}

# Image d'un contenu -> emplacement affiché quand l'élément n'a pas d'image.
CONTENT_DEFAULTS = {
    ("events.sportevent", "cover"): "default_event",
    ("facilities.facility", "cover"): "default_facility",
    ("offers.offer", "photo"): "default_offer",
    ("profiles.profile", "banner"): "default_profile_cover",
    ("profiles.profile", "avatar"): "default_member_photo",
}

# Images des contenus, présentées dans la médiathèque (section du back-office -> champ, page).
CONTENT_IMAGES = (
    ("evenements", "cover", "evenements", "Couvertures des événements"),
    ("espaces", "cover", "espaces", "Couvertures des espaces"),
    ("offres", "photo", "coachs", "Photos des offres"),
    ("produits", "photo", "boutique", "Photos des produits"),
    ("communautes", "banner", "communautes", "Bannières des communautés"),
    ("profils", "avatar", "espace-membre", "Photos de profil"),
)


def default_static(key: str) -> str:
    slot = SLOT_BY_KEY.get(key)
    return slot.default if slot else ""


def content_default_key(label_lower: str, field_name: str) -> str:
    return CONTENT_DEFAULTS.get((label_lower, field_name), "")
