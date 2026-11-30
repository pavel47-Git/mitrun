from .services import cart_count


def cart(request):
    """Nombre d'articles du panier, pour le badge de l'icône de l'en-tête."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"cart_count": 0}
    return {"cart_count": cart_count(user)}
