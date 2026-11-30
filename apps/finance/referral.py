"""
Parrainage (RG15) : à la première transaction réussie du filleul, le parrain
reçoit 2 % de son montant, plafonné à 50 000 XAF, une seule fois par filleul.
Le parrain demande ensuite le versement sur un numéro Mobile Money camerounais.
"""

import secrets

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.core.money import percent_of, to_xaf
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.payments.models import Payment, REFERENCE_ALPHABET

from .models import PlatformSettings, ReferralReward


def maybe_reward_sponsor(payment: Payment) -> ReferralReward | None:
    referee = payment.payer
    sponsor = referee.referred_by
    if sponsor is None or not sponsor.is_active or sponsor.pk == referee.pk:
        return None
    if ReferralReward.objects.filter(referee=referee).exists():
        return None
    # Une transaction remboursée aussitôt (créneau expiré…) n'ouvre pas droit à récompense.
    if not Payment.objects.filter(pk=payment.pk, status=Payment.Status.SUCCEEDED).exists():
        return None
    # Seule la toute première transaction réussie du filleul compte.
    earlier = Payment.objects.filter(
        payer=referee, status__in=[Payment.Status.SUCCEEDED, Payment.Status.REFUNDED], paid_at__lt=payment.paid_at
    ).exclude(pk=payment.pk)
    if earlier.exists():
        return None
    platform = PlatformSettings.load()
    amount = min(percent_of(payment.amount, platform.referral_rate), to_xaf(platform.referral_cap))
    if amount < 1:
        return None
    reward = ReferralReward.objects.create(sponsor=sponsor, referee=referee, payment=payment, amount=amount)
    notify(
        sponsor,
        Notification.Kind.REFERRAL_REWARD,
        f"Parrainage : {amount:.0f} XAF gagnés grâce à @{referee.username}",
        "Ton filleul a réalisé sa première transaction. Demande le versement depuis ta page Parrainage.",
        url=reverse("finance:referral"),
    )
    return reward


def cancel_for_payment(payment: Payment) -> int:
    """Une transaction remboursée n'ouvre plus droit à la récompense (si elle n'est pas déjà versée)."""
    return ReferralReward.objects.filter(payment=payment, status=ReferralReward.Status.AVAILABLE).update(
        status=ReferralReward.Status.CANCELLED, refusal_reason="Transaction du filleul remboursée."
    )


def _payout_reference() -> str:
    return "PAR-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


def _refusal_reason(reward: ReferralReward) -> str:
    """Vérification automatique avant versement. Renvoie un motif de refus, ou « » si tout est en ordre."""
    referee = reward.referee
    if not referee.is_active:
        return "Le compte du filleul n'est plus actif."
    if referee.referred_by_id != reward.sponsor_id:
        return "Le parrainage n'est pas cohérent avec le compte du filleul."
    if reward.payment.status != Payment.Status.SUCCEEDED:
        return "La transaction du filleul a été annulée ou remboursée."
    if reward.payment.payer_id != referee.pk:
        return "La transaction ne provient pas du filleul."
    return ""


def request_payout(sponsor, method: str, phone: str) -> dict:
    """
    Verse (simulation) toutes les récompenses disponibles du parrain.
    Renvoie {"paid": [...], "refused": [...], "reference": "PAR-…" ou ""}.
    """
    result = {"paid": [], "refused": [], "reference": ""}
    with transaction.atomic():
        rewards = list(
            ReferralReward.objects.select_for_update()
            .select_related("referee", "payment")
            .filter(sponsor=sponsor, status=ReferralReward.Status.AVAILABLE)
        )
        if not rewards:
            return result
        now = timezone.now()
        reference = _payout_reference()
        for reward in rewards:
            reward.requested_at = now
            reward.payout_method = method
            reward.payout_phone = phone
            reason = _refusal_reason(reward)
            if reason:
                reward.status = ReferralReward.Status.REFUSED
                reward.refusal_reason = reason
                result["refused"].append(reward)
            else:
                reward.status = ReferralReward.Status.PAID
                reward.paid_at = now
                reward.payout_reference = reference
                result["paid"].append(reward)
            reward.save()
        if result["paid"]:
            result["reference"] = reference
            total = sum(reward.amount for reward in result["paid"])
            notify(
                sponsor,
                Notification.Kind.REFERRAL_PAID,
                f"Versement de parrainage effectué : {total:.0f} XAF",
                f"Référence {reference}, envoyé sur ton compte {ReferralReward.PayoutMethod(method).label}.",
                url=reverse("finance:referral"),
            )
        for reward in result["refused"]:
            notify(
                sponsor,
                Notification.Kind.REFERRAL_REFUSED,
                f"Récompense de parrainage refusée (@{reward.referee.username})",
                reward.refusal_reason,
                url=reverse("finance:referral"),
            )
    return result
