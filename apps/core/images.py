"""
Normalisation des photos envoyées : orientation corrigée, recadrage au bon
format (au cas où le recadrage du navigateur aurait été contourné),
redimensionnement et réencodage en JPEG. Les métadonnées (EXIF, position
GPS…) disparaissent au passage.
"""

import uuid
from io import BytesIO

from django.core.files.base import ContentFile
from django.utils import timezone
from PIL import Image, ImageOps

BACKGROUND = (15, 18, 15)


def dated_upload_path(folder: str) -> str:
    """Chemin aléatoire, non devinable : avatars/2026/11/3f2a….jpg"""
    return f"{folder}/{timezone.now():%Y/%m}/{uuid.uuid4().hex}.jpg"


def _center_crop(image: Image.Image, ratio: float) -> Image.Image:
    width, height = image.size
    current = width / height
    if abs(current - ratio) / ratio < 0.01:
        return image
    if current > ratio:
        new_width = round(height * ratio)
        left = (width - new_width) // 2
        return image.crop((left, 0, left + new_width, height))
    new_height = round(width / ratio)
    top = (height - new_height) // 2
    return image.crop((0, top, width, top + new_height))


def normalize_image(uploaded, *, max_width: int, ratio: float | None = None, quality: int = 86) -> ContentFile:
    """Renvoie un fichier JPEG propre, prêt à être enregistré."""
    uploaded.seek(0)
    with Image.open(uploaded) as source:
        source.seek(0)
        image = ImageOps.exif_transpose(source)
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
            flattened = Image.new("RGB", image.size, BACKGROUND)
            flattened.paste(image, mask=image.getchannel("A"))
            image = flattened
        elif image.mode != "RGB":
            image = image.convert("RGB")
        if ratio:
            image = _center_crop(image, ratio)
        if image.width > max_width:
            new_height = round(image.height * max_width / image.width)
            image = image.resize((max_width, new_height), Image.Resampling.LANCZOS)
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=quality, optimize=True, progressive=True)
    uploaded.seek(0)
    return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.jpg")
