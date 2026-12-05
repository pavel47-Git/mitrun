from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Notification interne (cloche de l'en-tête)."""

    class Kind(models.TextChoices):
        PRO_APPLICATION = "pro_application", "Nouvelle demande pro"
        PRO_APPROVED = "pro_approved", "Demande pro acceptée"
        PRO_REJECTED = "pro_rejected", "Demande pro refusée"
        PAYMENT_SUCCEEDED = "payment_succeeded", "Paiement confirmé"
        PAYMENT_RECEIVED = "payment_received", "Paiement reçu"
        PAYMENT_REFUNDED = "payment_refunded", "Remboursement"
        BOOSTER_ACTIVATED = "booster_activated", "Booster activé"
        VERIFICATION_REQUEST = "verification_request", "Badge Vérifié à contrôler"
        VERIFIED_APPROVED = "verified_approved", "Badge Vérifié accordé"
        VERIFIED_REJECTED = "verified_rejected", "Badge Vérifié refusé"
        REFERRAL_REWARD = "referral_reward", "Récompense de parrainage"
        REFERRAL_PAID = "referral_paid", "Versement de parrainage"
        REFERRAL_REFUSED = "referral_refused", "Parrainage refusé"
        BOOKING_CREATED = "booking_created", "Réservation créée"
        BOOKING_CONFIRMED = "booking_confirmed", "Réservation confirmée"
        BOOKING_REFUSED = "booking_refused", "Réservation refusée"
        BOOKING_CANCELLED = "booking_cancelled", "Réservation annulée"
        REVIEW_RECEIVED = "review_received", "Nouvel avis"
        SUBSCRIPTION_NEW = "subscription_new", "Nouvelle souscription"
        SUBSCRIPTION_ACTIVATED = "subscription_activated", "Abonnement activé"
        SESSION_USED = "session_used", "Séance enregistrée"
        ORDER_RECEIVED = "order_received", "Nouvelle commande"
        ORDER_SHIPPED = "order_shipped", "Commande expédiée"
        ORDER_DELIVERED = "order_delivered", "Commande livrée"
        ORDER_CANCELLED = "order_cancelled", "Commande annulée"
        POST_COMMENT = "post_comment", "Nouveau commentaire"
        COMMENT_REPLY = "comment_reply", "Réponse à un commentaire"
        STORY_REACTION = "story_reaction", "Réaction à une story"
        REPORT_NEW = "report_new", "Nouveau signalement"
        NEW_MESSAGE = "new_message", "Nouveau message"
        COMMUNITY_REQUEST = "community_request", "Demande d'adhésion"
        COMMUNITY_ACCEPTED = "community_accepted", "Adhésion acceptée"
        EVENT_REGISTERED = "event_registered", "Nouvel inscrit"
        EVENT_CONFIRMED = "event_confirmed", "Inscription confirmée"
        EVENT_CANCELLED = "event_cancelled", "Inscription ou événement annulé"
        REMINDER = "reminder", "Rappel"
        TEAM_CONTRIBUTION = "team_contribution", "Cotisation : part payée"
        TEAM_COMPLETED = "team_completed", "Cotisation complète"
        TEAM_CLOSED = "team_closed", "Cotisation expirée ou annulée"
        SYSTEM = "system", "Information"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="destinataire",
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    kind = models.CharField("type", max_length=40, choices=Kind.choices, default=Kind.SYSTEM)
    title = models.CharField("titre", max_length=140)
    message = models.TextField("message", blank=True)
    url = models.CharField("lien", max_length=300, blank=True)
    is_read = models.BooleanField("lue", default=False)
    read_at = models.DateTimeField("lue le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "notification"
        verbose_name_plural = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["recipient", "is_read"])]

    def __str__(self) -> str:
        return f"{self.recipient} · {self.title}"
