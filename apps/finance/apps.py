from django.apps import AppConfig


class FinanceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.finance"
    label = "finance"
    verbose_name = "Finance"

    def ready(self):
        from apps.payments.models import Payment
        from apps.payments.registry import register

        from . import options, receivers  # noqa: F401  (connecte les signaux)

        register(Payment.Purpose.BOOSTER, on_success=options.activate_booster, on_refund=options.cancel_booster)
        register(
            Payment.Purpose.VERIFICATION,
            on_success=options.mark_verification_paid,
            on_cancel=options.cancel_unpaid_verification,
        )
