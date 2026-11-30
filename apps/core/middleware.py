from django.conf import settings


class SecurityHeadersMiddleware:
    """
    En-têtes de sécurité complémentaires à ceux de Django
    (la CSP, X-Frame-Options, nosniff, Referrer-Policy et COOP sont gérés
    par les middlewares natifs).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Permissions-Policy", settings.MITRUN_PERMISSIONS_POLICY)
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        return response


class ReminderMiddleware:
    """
    Rappels déclenchés à la navigation (cahier des charges 9.3) : au plus une
    vérification toutes les 10 minutes par membre connecté. Les requêtes de
    rafraîchissement (AJAX) et les fichiers statiques ne déclenchent rien.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and request.method == "GET"
            and request.headers.get("X-Requested-With") != "XMLHttpRequest"
            and not request.path.startswith((settings.STATIC_URL, settings.MEDIA_URL))
        ):
            from .reminders import maybe_send_for

            try:
                maybe_send_for(user)
            except Exception:  # un rappel raté ne doit jamais bloquer la page
                import logging

                logging.getLogger("mitrun.reminders").exception("Rappels : échec pour le membre %s", user.pk)
        return self.get_response(request)
