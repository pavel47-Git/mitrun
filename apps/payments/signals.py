"""
Signaux émis par les paiements. Ils sont envoyés à l'intérieur de la
transaction qui change le statut : si un effet échoue, rien n'est enregistré.

- payment_succeeded(payment, request) : une seule fois par paiement (RG16) ;
- payment_refunded(payment, reason, request).
"""

from django.dispatch import Signal

payment_succeeded = Signal()
payment_refunded = Signal()
