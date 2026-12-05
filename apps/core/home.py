"""
Contenu des sections de l'accueil (cahier des charges 4.2) et de la page À propos (4.3).
Chaque section est facultative : sans contenu, elle ne s'affiche pas.
"""

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from .models import AboutAuthor, FeaturedItem

DEFAULT_STORY = (
    "Au Cameroun, la pratique sportive est riche mais éparpillée. Un coach se trouve par le bouche-à-oreille, "
    "un terrain se réserve par téléphone, un équipement s'achète sans garantie et les groupes de sport vivent "
    "dans des messageries privées.\n\n"
    "MITRUN est né d'une idée simple : réunir sur une seule plateforme les sportifs, les coachs, les espaces, "
    "les vendeurs d'équipement et les organisateurs d'événements. Trouver, réserver, acheter et s'inscrire en "
    "quelques clics, avec un reçu vérifiable à chaque paiement."
)
DEFAULT_AUTHORS = "L'équipe MITRUN — conception et développement"

FEATURES = (
    ("stopwatch", "Coachs", "Des coachs validés par l'équipe, leurs forfaits, leurs avis, un contact direct."),
    ("pitch", "Espaces", "Terrains, salles, piscines et courts réservables à l'heure, avec calendrier."),
    ("store", "Boutique", "Équipement neuf ou d'occasion, commandes suivies, paiement Mobile Money."),
    ("users", "Communautés", "Les groupes de ton sport, leur chat, leurs sorties."),
    ("trophy", "Événements", "Courses, tournois et stages, inscription en un clic, rappel la veille."),
    ("grid", "Fil social", "Publications, stories et messages, comme sur les grands réseaux."),
)

BENEFITS = (
    ("heart", "Un cœur plus solide", "30 minutes d'activité par jour réduisent nettement le risque de maladies cardiovasculaires."),
    ("sun", "Un meilleur moral", "Le sport libère des endorphines, diminue le stress et améliore le sommeil."),
    ("users", "Du lien social", "S'entraîner en groupe crée des amitiés et entretient la motivation."),
    ("bolt", "Plus d'énergie", "Une activité régulière améliore l'endurance et la concentration au quotidien."),
)


def featured_items():
    now = timezone.now()
    return list(
        FeaturedItem.objects.filter(is_active=True)
        .filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
        .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))[:6]
    )


def home_coaches(limit: int = 10):
    from apps.professional_profiles.models import CoachProfile
    from apps.profiles.services import decorate_coaches

    return list(
        decorate_coaches(CoachProfile.objects.filter(is_active=True, user__is_active=True).select_related("user", "user__profile"))
        .order_by("-is_boosted", "-is_verified", "-validated_at")[:limit]
    )


def home_events():
    """Les 4 cartes empilées de la section « Événements » (règles de sélection : apps.events.services)."""
    from apps.events.services import home_events as select_home_events

    return select_home_events()


def home_facilities(limit: int = 9):
    from django.db.models import Exists, OuterRef

    from apps.facilities.models import Facility
    from apps.finance.models import BoostSubscription

    now = timezone.now()
    boosted = BoostSubscription.objects.filter(user=OuterRef("manager"), is_cancelled=False, starts_at__lte=now, ends_at__gt=now)
    return list(
        Facility.objects.filter(status=Facility.Status.PUBLISHED, manager__is_active=True)
        .annotate(is_boosted=Exists(boosted))
        .order_by("-is_boosted", "-created_at")[:limit]
    )


def home_products(limit: int = 12):
    from apps.marketplace.services import visible_products

    return list(visible_products().order_by("-is_boosted", "-created_at")[:limit])


def booster_card(user) -> dict:
    from apps.finance.models import PlatformSettings
    from apps.professional_profiles.services import validated_activities

    platform = PlatformSettings.load()
    return {
        "price": platform.booster_price,
        "days": platform.month_days,
        "is_pro": bool(validated_activities(user)) if user.is_authenticated else False,
    }


def about_context() -> dict:
    from apps.communities.models import Community
    from apps.events.models import SportEvent
    from apps.facilities.models import Facility
    from apps.finance.models import PlatformSettings
    from apps.marketplace.services import visible_products
    from apps.professional_profiles.models import CoachProfile

    platform = PlatformSettings.load()
    story = (platform.about_story or DEFAULT_STORY).strip()
    # Cartes « Les auteurs » : fiches du back-office (photo, rôle, présentation) ;
    # à défaut, la liste en texte des paramètres (un auteur par ligne).
    authors = list(AboutAuthor.objects.filter(is_active=True))
    if not authors:
        for line in (platform.about_authors or DEFAULT_AUTHORS).splitlines():
            line = line.strip()
            if not line:
                continue
            name, _, role = line.partition("—") if "—" in line else line.partition(" - ")
            name = name.strip()
            authors.append({"first_name": name, "last_name": "", "full_name": name, "role": role.strip(),
                            "bio": "", "photo": None, "initial": name[:1].upper()})
    return {
        "story": [paragraph.strip() for paragraph in story.split("\n\n") if paragraph.strip()],
        "authors": authors,
        "features": FEATURES,
        "benefits": BENEFITS,
        "platform": platform,
        "counters": [
            {"value": get_user_model().objects.filter(is_active=True).count(), "label": "membres"},
            {"value": CoachProfile.objects.filter(is_active=True).count(), "label": "coachs validés"},
            {"value": Facility.objects.filter(status=Facility.Status.PUBLISHED).count(), "label": "espaces sportifs"},
            {"value": visible_products().count(), "label": "produits en boutique"},
            {"value": Community.objects.filter(is_active=True).count(), "label": "communautés"},
            {"value": SportEvent.objects.filter(status__in=(SportEvent.Status.PUBLISHED, SportEvent.Status.FINISHED)).count(), "label": "événements"},
        ],
    }
