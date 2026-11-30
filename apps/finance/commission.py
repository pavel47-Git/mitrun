"""
Commission de MITRUN (RG11) : 5 % du brut, arrondi à l'unité, prélevé sur
chaque transaction d'un pro après sa période de démarrage offert :
- boutique : 10 premières ventes ;
- coach : tant que son profil n'a pas reçu 7 visites uniques ;
- espace : tant que l'espace n'a pas reçu 7 visites uniques.
"""

from dataclasses import dataclass
from decimal import Decimal

from apps.core.money import ZERO, percent_of, to_xaf
from apps.payments.models import Payment

from .models import LedgerEntry, PlatformSettings, ProClick
from .visits import unique_visits

SELLER = "seller"
COACH = "coach"
FACILITY_MANAGER = "facility_manager"


@dataclass(frozen=True)
class Breakdown:
    gross: Decimal
    commission: Decimal
    net: Decimal
    rate: Decimal
    franchise: bool


def prior_sales(seller) -> int:
    """Ventes déjà réussies de la boutique (hors remboursements)."""
    return LedgerEntry.objects.filter(
        beneficiary=seller, activity=SELLER, kind=LedgerEntry.Kind.SALE, refunded_at__isnull=True
    ).count()


def franchise_applies(payment: Payment, platform: PlatformSettings) -> bool:
    if payment.activity == SELLER:
        return prior_sales(payment.beneficiary) < platform.shop_free_sales
    if payment.activity == COACH:
        return unique_visits(ProClick.Kind.COACH, payment.beneficiary_id) < platform.coach_free_visits
    if payment.activity == FACILITY_MANAGER:
        return unique_visits(ProClick.Kind.FACILITY, payment.franchise_object_id) < platform.facility_free_visits
    return False


def compute(payment: Payment, platform: PlatformSettings | None = None) -> Breakdown:
    platform = platform or PlatformSettings.load()
    gross = to_xaf(payment.amount)
    if payment.beneficiary_id is None:
        # Service vendu par MITRUN (Booster, badge Vérifié) : tout revient à la plateforme.
        return Breakdown(gross, gross, ZERO, Decimal("100"), False)
    franchise = franchise_applies(payment, platform)
    commission = ZERO if franchise else percent_of(gross, platform.commission_rate)
    return Breakdown(gross, commission, gross - commission, platform.commission_rate, franchise)
