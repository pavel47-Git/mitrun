from django.apps import AppConfig


class BookingsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.bookings"
    label = "bookings"
    verbose_name = "Réservations"

    def ready(self):
        from apps.payments.models import Payment
        from apps.payments.registry import register

        from . import services, team

        register(Payment.Purpose.BOOKING, on_success=services.on_payment_success, on_cancel=services.on_payment_cancel)
        register(Payment.Purpose.TEAM, on_success=team.on_payment_success)
