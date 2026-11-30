"""
Contrôle du vrai contenu des fichiers envoyés.

L'extension et le type annoncé par le navigateur ne suffisent pas : on lit
la signature binaire (« nombre magique ») du fichier. Un faux « .jpg » est
refusé. Les images sont en plus décodées par Pillow.
"""

import os

from django.core.exceptions import ValidationError
from django.template.defaultfilters import filesizeformat
from django.utils.deconstruct import deconstructible
from PIL import Image, UnidentifiedImageError

MB = 1024 * 1024

# Taille maximale par famille de fichiers.
MAX_BYTES = {
    "image": 5 * MB,
    "video": 30 * MB,
    "audio": 10 * MB,
    "pdf": 10 * MB,
}

# Formats acceptés par famille.
KIND_FORMATS = {
    "image": {"jpeg", "png", "gif", "webp"},
    "video": {"mp4", "quicktime", "webm"},
    "audio": {"webm", "ogg", "mp3", "wav", "m4a", "mp4"},
    "pdf": {"pdf"},
}

# Extensions cohérentes avec chaque format détecté.
FORMAT_EXTENSIONS = {
    "jpeg": {".jpg", ".jpeg", ".jfif"},
    "png": {".png"},
    "gif": {".gif"},
    "webp": {".webp"},
    "pdf": {".pdf"},
    "mp4": {".mp4", ".m4v", ".m4a"},
    "quicktime": {".mov"},
    "m4a": {".m4a", ".mp4"},
    "webm": {".webm", ".weba"},
    "ogg": {".ogg", ".oga", ".opus"},
    "mp3": {".mp3"},
    "wav": {".wav"},
}

KIND_LABELS = {
    "image": "une photo (JPEG, PNG, WebP ou GIF)",
    "video": "une vidéo (MP4, MOV ou WebM)",
    "audio": "un fichier audio",
    "pdf": "un document PDF",
}


def detect_format(head: bytes) -> str | None:
    """Identifie le format à partir des premiers octets du fichier."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand == b"qt  ":
            return "quicktime"
        if brand in (b"M4A ", b"M4B "):
            return "m4a"
        return "mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if head.startswith(b"OggS"):
        return "ogg"
    if head.startswith(b"ID3") or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    return None


def _read_head(file, size: int = 64) -> bytes:
    position = file.tell() if hasattr(file, "tell") else 0
    file.seek(0)
    head = file.read(size)
    file.seek(position)
    return head


def _check_image(file) -> None:
    position = file.tell()
    try:
        file.seek(0)
        with Image.open(file) as image:
            image.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("Cette image est illisible ou corrompue.", code="invalid_image") from exc
    finally:
        file.seek(position)


def inspect_upload(file, kinds, max_bytes: int | None = None) -> tuple[str, str]:
    """
    Vérifie un fichier envoyé. ``kinds`` est une famille (« image ») ou une
    liste de familles. Renvoie (famille, format) ou lève ValidationError.
    """
    if isinstance(kinds, str):
        kinds = (kinds,)
    if file is None:
        raise ValidationError("Aucun fichier reçu.", code="missing")

    head = _read_head(file)
    fmt = detect_format(head)
    kind = next((k for k in kinds if fmt in KIND_FORMATS[k]), None)
    if fmt is None or kind is None:
        expected = " ou ".join(KIND_LABELS[k] for k in kinds)
        raise ValidationError(
            f"Le contenu de ce fichier n'est pas valide : envoyez {expected}.",
            code="invalid_signature",
        )

    extension = os.path.splitext(getattr(file, "name", "") or "")[1].lower()
    if extension and extension not in FORMAT_EXTENSIONS[fmt]:
        raise ValidationError(
            "L'extension du fichier ne correspond pas à son contenu réel.",
            code="extension_mismatch",
        )

    limit = max_bytes if max_bytes is not None else MAX_BYTES[kind]
    size = getattr(file, "size", None)
    if size is not None and size > limit:
        raise ValidationError(
            f"Fichier trop lourd : {filesizeformat(limit)} maximum.",
            code="too_large",
        )

    if kind == "image":
        _check_image(file)
    return kind, fmt


@deconstructible
class UploadValidator:
    """Validateur réutilisable sur un champ de modèle ou de formulaire."""

    def __init__(self, kinds, max_bytes: int | None = None):
        self.kinds = (kinds,) if isinstance(kinds, str) else tuple(kinds)
        self.max_bytes = max_bytes

    def __call__(self, file):
        inspect_upload(file, self.kinds, self.max_bytes)

    def __eq__(self, other):
        return (
            isinstance(other, UploadValidator)
            and self.kinds == other.kinds
            and self.max_bytes == other.max_bytes
        )

    def __hash__(self):
        return hash((self.kinds, self.max_bytes))


validate_image = UploadValidator("image")
validate_video = UploadValidator("video")
validate_audio = UploadValidator("audio")
validate_pdf = UploadValidator("pdf")
