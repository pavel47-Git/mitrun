from django.contrib import messages

from .services import ensure_valid_mode


class ActiveModeMiddleware:
    """
    Si l'activité pro du mode actif a été suspendue par l'équipe, le membre
    revient automatiquement à son compte personnel.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and ensure_valid_mode(user):
            messages.info(request, "Cette activité n'est plus active : tu es revenu sur ton compte personnel.")
        return self.get_response(request)
