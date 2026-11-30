"""
Santé de l'activité (cahier des charges 11.2) : score sur 100 et conseils, en comparant
les 30 derniers jours aux 30 précédents (abonnés, publications, et selon le métier :
commandes, réservations, souscriptions ou inscriptions).

Chaque indicateur reçoit une note sur 100 :
- en progression ou stable avec de l'activité : de 60 à 100 selon la progression ;
- en baisse : de 0 à 60 selon l'ampleur de la baisse ;
- aucune activité sur les deux périodes : 25.
Le score est la moyenne pondérée ; l'activité du métier pèse double.
"""

from dataclasses import dataclass, field

from apps.finance.options import is_boosted, is_verified
from apps.professional_profiles.models import Activity
from apps.professional_profiles.services import validated_activities

from .stats import window_counts

BUSINESS_KEYS = ("orders", "bookings", "subscriptions", "registrations")
IDLE_SCORE = 25


@dataclass
class Health:
    score: int
    grade: str
    tone: str
    details: list = field(default_factory=list)
    advice: list = field(default_factory=list)


def metric_score(current: int, previous: int) -> int:
    if current == 0 and previous == 0:
        return IDLE_SCORE
    if previous == 0:
        return 100
    change = (current - previous) / previous
    if change >= 0:
        return min(100, round(60 + 40 * min(change, 1)))
    return max(0, round(60 * (1 + change)))


def grade_of(score: int) -> tuple[str, str]:
    if score >= 80:
        return "Excellente", "excellent"
    if score >= 60:
        return "Bonne", "good"
    if score >= 40:
        return "À relancer", "warning"
    return "Faible", "low"


def _advice(user, rows: dict) -> list[str]:
    activities = validated_activities(user)
    tips = []
    posts_now = rows["posts"][2]
    if posts_now == 0:
        tips.append("Publie au moins une fois par semaine : une photo d'entraînement, une offre, un résultat. Les membres actifs apparaissent davantage dans « Pour toi ».")
    elif posts_now < rows["posts"][3]:
        tips.append("Tu publies moins qu'avant : garde un rythme régulier pour rester visible dans le fil.")
    if rows["followers"][2] < rows["followers"][3]:
        tips.append("Tu gagnes moins d'abonnés que le mois dernier : partage ton profil dans tes communautés et réponds aux commentaires.")
    for key in BUSINESS_KEYS:
        if key in rows and rows[key][2] < rows[key][3]:
            tips.append(f"{rows[key][0]} en baisse sur 30 jours : mets en avant une offre pro dans le fil, avec son prix et son bouton.")
            break
    if Activity.SELLER in activities:
        from apps.marketplace.models import Product

        out = Product.objects.filter(shop__owner=user, is_visible=True, stock=0).count()
        if out:
            tips.append(f"{out} produit(s) en rupture de stock : réapprovisionne-les pour ne pas perdre de ventes.")
    if Activity.FACILITY_MANAGER in activities:
        from apps.facilities.models import Facility

        drafts = Facility.objects.filter(manager=user, status=Facility.Status.DRAFT).count()
        if drafts:
            tips.append(f"{drafts} espace(s) en brouillon : publie-les pour recevoir des réservations.")
    if Activity.COACH in activities or Activity.FACILITY_MANAGER in activities:
        from apps.offers.models import Offer

        if not Offer.objects.filter(owner=user, is_active=True).exists():
            tips.append("Crée un forfait ou un abonnement : les revenus récurrents stabilisent ton activité.")
    if Activity.ORGANIZER in activities:
        from django.utils import timezone

        from apps.events.models import SportEvent

        if not SportEvent.objects.filter(organizer=user, status=SportEvent.Status.PUBLISHED, starts_at__gt=timezone.now()).exists():
            tips.append("Aucun événement à venir : publie ta prochaine date pour ouvrir les inscriptions.")
    if not is_verified(user):
        tips.append("Le badge Vérifié rassure les clients : demande-le depuis « Booster & Vérifié ».")
    if not is_boosted(user):
        tips.append("Le Booster te place en tête des listes, de la recherche et des offres du fil.")
    return tips[:5]


def compute(user) -> Health:
    rows = window_counts(user)
    details = []
    weighted, weights = 0, 0
    for key in ("followers", "posts", *BUSINESS_KEYS):
        if key not in rows:
            continue
        label, _, current, previous = rows[key]
        score = metric_score(current, previous)
        weight = 2 if key in BUSINESS_KEYS else 1
        weighted += score * weight
        weights += weight
        details.append({"label": label, "current": current, "previous": previous, "score": score})
    score = round(weighted / weights) if weights else IDLE_SCORE
    grade, tone = grade_of(score)
    return Health(score=score, grade=grade, tone=tone, details=details, advice=_advice(user, rows))
