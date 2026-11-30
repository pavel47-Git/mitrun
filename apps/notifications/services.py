"""Envoi et lecture des notifications internes."""

from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Notification


def _internal_url(url: str) -> str:
    """Seuls les liens internes au site sont conservés."""
    url = (url or "").strip()
    return url if url.startswith("/") and not url.startswith("//") else ""


def notify(recipient, kind, title: str, message: str = "", url: str = "") -> Notification:
    return Notification.objects.create(
        recipient=recipient,
        kind=kind,
        title=title[:140],
        message=message,
        url=_internal_url(url),
    )


def notify_staff(kind, title: str, message: str = "", url: str = "") -> int:
    """Prévient chaque membre actif de l'équipe. Renvoie le nombre de notifications créées."""
    staff = get_user_model().objects.filter(is_staff=True, is_active=True)
    notifications = [
        Notification(recipient=member, kind=kind, title=title[:140], message=message, url=_internal_url(url))
        for member in staff
    ]
    Notification.objects.bulk_create(notifications)
    return len(notifications)


def unread_count(user) -> int:
    if not user.is_authenticated:
        return 0
    return Notification.objects.filter(recipient=user, is_read=False).count()


def mark_read(notification: Notification) -> None:
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])


def mark_all_read(user) -> int:
    return Notification.objects.filter(recipient=user, is_read=False).update(is_read=True, read_at=timezone.now())
