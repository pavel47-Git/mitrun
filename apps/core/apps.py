from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"
    verbose_name = "Socle MITRUN"

    def ready(self):
        from . import assets  # noqa: F401  (signaux qui vident le cache des visuels)
