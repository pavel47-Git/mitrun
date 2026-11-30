from functools import wraps
from urllib.parse import urlencode

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.urls import reverse

from apps.core.http import is_ajax, wants_json
from apps.core.security import is_safe_url


def member_required(view_func):
    """
    Réservé aux membres connectés. Un visiteur est envoyé vers la fenêtre de
    connexion puis ramené à sa page : réponse JSON 401 pour les appels AJAX
    (le JavaScript ouvre la fenêtre), redirection sinon.
    """

    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if request.user.is_authenticated:
            return view_func(request, *args, **kwargs)
        # Après la connexion, on revient sur la page d'où vient l'action.
        next_url = request.get_full_path()
        if request.method != "GET":
            referer = request.headers.get("Referer", "")
            next_url = referer if is_safe_url(request, referer) else "/"
        login_url = reverse("accounts:login")
        if is_ajax(request) or wants_json(request):
            return JsonResponse(
                {
                    "ok": False,
                    "error": "Connectez-vous pour continuer.",
                    "login_url": f"{login_url}?{urlencode({'next': next_url})}",
                },
                status=401,
            )
        return redirect_to_login(next_url, login_url)

    return wrapped


def staff_required(view_func):
    """
    Réservé à l'équipe MITRUN (is_staff, compte actif). Un visiteur passe par la
    connexion ; un membre qui n'est pas de l'équipe reçoit une erreur 403.
    """

    @wraps(view_func)
    @member_required
    def wrapped(request, *args, **kwargs):
        if not (request.user.is_active and request.user.is_staff):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped
