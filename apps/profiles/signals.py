from django.conf import settings
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Profile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    """Chaque membre a un profil dès son inscription."""
    if created:
        Profile.objects.get_or_create(user=instance)


@receiver(post_delete, sender=Profile)
def delete_profile_files(sender, instance, **kwargs):
    """Supprime la photo et la bannière du disque avec le profil."""
    for field in (instance.avatar, instance.banner):
        if field and field.name:
            field.storage.delete(field.name)
