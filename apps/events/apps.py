from django.apps import AppConfig


class EventsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.events"
    label = "events"
    verbose_name = "Événements"

    def ready(self):
        from apps.payments.models import Payment
        from apps.payments.registry import register

        from . import services

        register(
            Payment.Purpose.EVENT,
            on_success=services.on_payment_success,
            on_refund=services.on_payment_refund,
            on_cancel=services.on_payment_cancel,
        )
