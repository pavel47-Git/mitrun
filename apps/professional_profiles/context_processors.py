from .services import available_modes


def account_modes(request):
    """Comptes disponibles pour le sélecteur « Changer de compte » de l'en-tête."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"account_modes": []}
    return {"account_modes": available_modes(user)}
