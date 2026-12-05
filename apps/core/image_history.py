"""
Historique des images des contenus (couverture d'un événement, photo d'un produit,
bannière de page…), sur le modèle de la médiathèque des visuels du site :

- remplacer une image ne supprime jamais l'ancienne : elle reste dans l'historique ;
- « Annuler » remet ce qui était en ligne juste avant (un second clic refait) ;
- l'image d'origine de l'élément (celle de son auteur, ou l'image par défaut du site)
  est notée à la première modification et se restaure à tout moment ;
- « Supprimer l'image » vide le champ : le site affiche alors l'image par défaut.

Les fichiers ne sont jamais modifiés ; seul le champ de l'élément change.
"""

from django.contrib.contenttypes.models import ContentType
from django.core.files.storage import default_storage
from django.db import models, transaction

from .models import ImageSlot, ImageVersion


def _content_type(instance):
    return ContentType.objects.get_for_model(instance, for_concrete_model=False)


def current_name(instance, field_name: str) -> str:
    value = getattr(instance, field_name)
    return value.name if value else ""


def slot_for(instance, field_name: str, create: bool = False) -> ImageSlot | None:
    lookup = {"content_type": _content_type(instance), "object_id": instance.pk, "field_name": field_name}
    slot = ImageSlot.objects.filter(**lookup).first()
    if slot is None and create:
        # Première modification : l'image en ligne devient « l'image d'origine ».
        slot = ImageSlot.objects.create(**lookup, original_name=current_name(instance, field_name))
    return slot


def can_clear(instance, field_name: str) -> bool:
    """Un champ image facultatif peut être vidé (le site affiche alors l'image par défaut)."""
    return bool(instance._meta.get_field(field_name).blank)


def _save_field(instance, field_name: str):
    update_fields = [field_name]
    for field in instance._meta.concrete_fields:
        if isinstance(field, models.DateTimeField) and getattr(field, "auto_now", False):
            update_fields.append(field.name)
    instance.save(update_fields=update_fields)


def _remember(slot: ImageSlot, before: str):
    slot.previous_name = before
    slot.can_undo = True
    slot.save(update_fields=["previous_name", "can_undo", "updated_at"])


@transaction.atomic
def replace(instance, field_name: str, upload, user=None) -> ImageVersion:
    """Met en ligne un nouveau fichier ; l'ancien reste dans l'historique."""
    slot = slot_for(instance, field_name, create=True)
    before = current_name(instance, field_name)
    getattr(instance, field_name).save(upload.name, upload, save=False)
    _save_field(instance, field_name)
    version = ImageVersion.objects.create(
        slot=slot, name=current_name(instance, field_name),
        created_by=user if getattr(user, "is_authenticated", False) else None,
    )
    _remember(slot, before)
    return version


@transaction.atomic
def put_online(instance, field_name: str, name: str) -> bool:
    """Remet en ligne un fichier déjà connu (ou « » : l'image par défaut). Renvoie False si rien ne change."""
    before = current_name(instance, field_name)
    if name == before:
        return False
    if not name and not can_clear(instance, field_name):
        raise ValueError("Cette image est obligatoire.")
    slot = slot_for(instance, field_name, create=True)
    setattr(instance, field_name, name)
    _save_field(instance, field_name)
    _remember(slot, before)
    return True


def undo(instance, field_name: str) -> bool:
    slot = slot_for(instance, field_name)
    if slot is None or not slot.can_undo:
        return False
    if not slot.previous_name and not can_clear(instance, field_name):
        return False
    return put_online(instance, field_name, slot.previous_name)


def restore_original(instance, field_name: str) -> bool:
    slot = slot_for(instance, field_name)
    if slot is None:
        return False
    return put_online(instance, field_name, slot.original_name)


def record_change(instance, field_name: str, before: str, user=None) -> None:
    """
    Image changée par le formulaire de modification du back-office : on garde
    l'ancienne dans l'historique, comme pour un remplacement depuis la fiche.
    """
    after = current_name(instance, field_name)
    if before == after:
        return
    lookup = {"content_type": _content_type(instance), "object_id": instance.pk, "field_name": field_name}
    slot, _ = ImageSlot.objects.get_or_create(**lookup, defaults={"original_name": before})
    if after and not slot.versions.filter(name=after).exists():
        ImageVersion.objects.create(
            slot=slot, name=after, created_by=user if getattr(user, "is_authenticated", False) else None,
        )
    _remember(slot, before)


def history(instance, field_name: str) -> dict:
    """État de l'image pour la fiche : versions, original, possibilités."""
    slot = slot_for(instance, field_name)
    live = current_name(instance, field_name)
    versions = list(slot.versions.select_related("created_by")) if slot else []
    original = slot.original_name if slot else live
    return {
        "slot": slot,
        "live": live,
        "versions": [
            {"version": version, "current": version.name == live, "original": version.name == original}
            for version in versions
        ],
        "original_name": original,
        "original_url": default_storage.url(original) if original else "",
        "is_original": live == original,
        "can_undo": bool(
            slot and slot.can_undo and slot.previous_name != live
            and (slot.previous_name or can_clear(instance, field_name))
        ),
        "can_clear": bool(live) and can_clear(instance, field_name),
    }


def version_in_use(version: ImageVersion) -> bool:
    slot = version.slot
    instance = slot.content_type.get_object_for_this_type(pk=slot.object_id)
    return version.name in {current_name(instance, slot.field_name), slot.original_name, slot.previous_name}


def forget(instance) -> None:
    """Efface l'historique d'un élément supprimé (son numéro ne doit rien transmettre)."""
    ImageSlot.objects.filter(content_type=_content_type(instance), object_id=instance.pk).delete()
