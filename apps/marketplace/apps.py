from django.apps import AppConfig


class MarketplaceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.marketplace"
    label = "marketplace"
    verbose_name = "Boutique"

    def ready(self):
        from apps.payments.models import Payment
        from apps.payments.registry import register

        from . import services

        register(
            Payment.Purpose.ORDER,
            on_success=services.on_payment_success,
            on_refund=services.on_payment_refund,
            on_cancel=services.on_payment_cancel,
        )
