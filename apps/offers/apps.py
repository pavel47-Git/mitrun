from django.apps import AppConfig


class OffersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.offers"
    label = "offers"
    verbose_name = "Offres et souscriptions"

    def ready(self):
        from apps.payments.models import Payment
        from apps.payments.registry import register

        from . import services

        register(
            Payment.Purpose.SUBSCRIPTION,
            on_success=services.activate,
            on_refund=services.mark_refunded,
            on_cancel=services.cancel_pending,
        )
