"""Différences avant / après une modification, pour le journal d'audit."""

from django.db.models.fields.files import FieldFile

SECRET_FIELDS = {"password"}
MAX_VALUE = 120


def _plain(value) -> str:
    if isinstance(value, FieldFile):
        return value.name or ""
    if value is None:
        return ""
    if hasattr(value, "_meta"):
        return f"{value._meta.verbose_name} n° {value.pk}"
    return str(value)[:MAX_VALUE]


def snapshot(instance, names) -> dict:
    data = {}
    for name in names:
        try:
            field = instance._meta.get_field(name)
        except Exception:  # noqa: BLE001 - champ de formulaire hors modèle
            continue
        if field.many_to_many or field.one_to_many:
            continue
        attname = getattr(field, "attname", name)
        data[name] = getattr(instance, attname, None)
    return data


def diff(before: dict, after: dict) -> dict:
    """{champ: [avant, après]} pour les seuls champs modifiés ; les secrets sont masqués."""
    changes = {}
    for name, old in before.items():
        new = after.get(name)
        if _plain(old) == _plain(new):
            continue
        if name in SECRET_FIELDS:
            changes[name] = ["••••", "••••"]
        else:
            changes[name] = [_plain(old), _plain(new)]
    return changes
