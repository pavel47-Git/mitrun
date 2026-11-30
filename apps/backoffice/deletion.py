"""
Suppression depuis le back-office.

Règle du cahier des charges : un élément lié à un paiement ne peut pas être
supprimé. On simule la suppression avec le Collector de Django (sans rien
effacer) pour connaître tout ce qui partirait en cascade : si un paiement, une
écriture du grand livre, un reçu ou un élément payé en fait partie, ou si une
relation protégée l'interdit, la suppression est refusée avec la raison.
"""

from dataclasses import dataclass, field

from django.db import router
from django.db.models.deletion import Collector, ProtectedError, RestrictedError

from apps.finance.models import LedgerEntry, Receipt
from apps.payments.models import Payment

PAYMENT_MODELS = (Payment, LedgerEntry, Receipt)


@dataclass
class DeletionPlan:
    blocked: str = ""
    cascade: list[tuple[str, int]] = field(default_factory=list)

    @property
    def allowed(self) -> bool:
        return not self.blocked


def _is_paid(instance) -> bool:
    return bool(getattr(instance, "payment_id", None))


def _label(model, count: int) -> str:
    meta = model._meta
    return str(meta.verbose_name if count == 1 else meta.verbose_name_plural)


def deletion_plan(obj) -> DeletionPlan:
    plan = DeletionPlan()
    if isinstance(obj, PAYMENT_MODELS):
        plan.blocked = "Les paiements, le grand livre et les reçus sont conservés : ils ne se suppriment pas."
        return plan
    if _is_paid(obj):
        plan.blocked = "Cet élément est lié à un paiement : il ne peut pas être supprimé. Annule-le ou désactive-le plutôt."
        return plan

    collector = Collector(using=router.db_for_write(obj.__class__), origin=obj)
    try:
        collector.collect([obj])
    except (ProtectedError, RestrictedError) as error:
        protected = list(getattr(error, "protected_objects", None) or getattr(error, "restricted_objects", None) or [])
        names = sorted({str(item._meta.verbose_name_plural) for item in protected[:50]})
        detail = f" ({', '.join(names)})" if names else ""
        plan.blocked = f"Des éléments liés empêchent la suppression{detail}. Ils doivent rester pour l'historique."
        return plan

    counts: dict = {}
    for model, instances in collector.data.items():
        if issubclass(model, PAYMENT_MODELS):
            plan.blocked = "La suppression effacerait des paiements, des écritures ou des reçus : elle est refusée."
            return plan
        if any(_is_paid(instance) for instance in instances if instance is not obj):
            plan.blocked = (
                f"Des {model._meta.verbose_name_plural} liés à des paiements dépendent de cet élément : suppression refusée."
            )
            return plan
        counts[model] = counts.get(model, 0) + len([instance for instance in instances if instance is not obj])
    for queryset in collector.fast_deletes:
        model = queryset.model
        if issubclass(model, PAYMENT_MODELS):
            plan.blocked = "La suppression effacerait des paiements, des écritures ou des reçus : elle est refusée."
            return plan
        if any(f.name == "payment" for f in model._meta.concrete_fields) and queryset.filter(payment__isnull=False).exists():
            plan.blocked = (
                f"Des {model._meta.verbose_name_plural} liés à des paiements dépendent de cet élément : suppression refusée."
            )
            return plan
        counts[model] = counts.get(model, 0) + queryset.count()

    plan.cascade = sorted(
        ((_label(model, count), count) for model, count in counts.items() if count),
        key=lambda item: -item[1],
    )
    return plan
