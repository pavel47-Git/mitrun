from .services import unread_total


def messages_badge(request):
    """Nombre de discussions non lues, pour la pastille de l'icône Messages."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"unread_conversations": 0}
    return {"unread_conversations": unread_total(user)}
