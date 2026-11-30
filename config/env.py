"""
Lecture du fichier .env sans dépendance externe.

Les réglages sensibles (clé secrète, débogage, hôtes autorisés, SMTP) vivent
dans le fichier .env à la racine du projet, jamais dans le code. Une variable
déjà définie dans l'environnement du système garde la priorité.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

TRUE_VALUES = {"1", "true", "yes", "on", "oui"}


def load_env_file(path: Path) -> None:
    """Charge les paires CLE=valeur du fichier dans os.environ."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ.setdefault(key, value)


def env(name: str, default: str | None = None, *, required: bool = False) -> str:
    value = os.environ.get(name)
    if value is None or value == "":
        if required:
            raise ImproperlyConfigured(
                f"La variable {name} est obligatoire : renseignez-la dans le fichier .env."
            )
        return default if default is not None else ""
    return value


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in TRUE_VALUES


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"La variable {name} doit être un nombre entier.") from exc


def env_list(name: str, default: str = "") -> list[str]:
    value = os.environ.get(name)
    if value is None or value == "":
        value = default
    return [item.strip() for item in value.split(",") if item.strip()]
