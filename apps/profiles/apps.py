from django.apps import AppConfig


class ProfilesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.profiles"
    label = "profiles"
    verbose_name = "Profils"

    def ready(self):
        from . import signals  # noqa: F401  (enregistre les signaux)
