"""
Ce qui est activé par un paiement selon son objet. Chaque application
déclare ses fonctions (commande, réservation, Booster…) au démarrage :

    register("booster", on_success=activate_booster, on_refund=cancel_booster)
"""

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class PurposeHandler:
    on_success: Callable | None = None
    on_refund: Callable | None = None
    on_cancel: Callable | None = None


_HANDLERS: dict[str, PurposeHandler] = {}


def register(purpose: str, *, on_success=None, on_refund=None, on_cancel=None) -> None:
    _HANDLERS[purpose] = PurposeHandler(on_success, on_refund, on_cancel)


def get_handler(purpose: str) -> PurposeHandler:
    return _HANDLERS.get(purpose, PurposeHandler())
