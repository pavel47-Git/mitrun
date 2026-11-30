"""
Durée d'une vidéo envoyée, lue directement dans le conteneur, sans outil externe :
- MP4 / MOV : boîte « mvhd » de la boîte « moov » (échelle de temps et durée) ;
- WebM : élément « Info » (TimecodeScale et Duration).
Renvoie None si la durée est introuvable (fichier tronqué ou WebM sans durée).
"""

import struct

READ_LIMIT = 1024 * 1024  # un WebM range sa durée dans le premier mégaoctet


def _mp4_duration(file) -> float | None:
    file.seek(0, 2)
    end = file.tell()
    offset = 0
    while offset + 8 <= end:
        file.seek(offset)
        header = file.read(8)
        if len(header) < 8:
            return None
        size, kind = struct.unpack(">I4s", header)
        header_size = 8
        if size == 1:
            large = file.read(8)
            if len(large) < 8:
                return None
            size = struct.unpack(">Q", large)[0]
            header_size = 16
        elif size == 0:
            size = end - offset
        if size < header_size:
            return None
        if kind == b"moov":
            return _mvhd_in(file, offset + header_size, offset + size)
        offset += size
    return None


def _mvhd_in(file, start: int, stop: int) -> float | None:
    offset = start
    while offset + 8 <= stop:
        file.seek(offset)
        size, kind = struct.unpack(">I4s", file.read(8))
        if size < 8:
            return None
        if kind == b"mvhd":
            version = file.read(4)[0]
            if version == 1:
                file.read(16)
                timescale, duration = struct.unpack(">IQ", file.read(12))
            else:
                file.read(8)
                timescale, duration = struct.unpack(">II", file.read(8))
            return duration / timescale if timescale else None
        offset += size
    return None


def _vint(data: bytes, pos: int, keep_marker: bool = False) -> tuple[int, int]:
    """Entier de longueur variable EBML. Renvoie (valeur, position suivante)."""
    first = data[pos]
    length = 1
    mask = 0x80
    while length <= 8 and not first & mask:
        mask >>= 1
        length += 1
    if length > 8 or pos + length > len(data):
        raise ValueError("vint invalide")
    value = first if keep_marker else first & (mask - 1)
    for byte in data[pos + 1 : pos + length]:
        value = (value << 8) | byte
    return value, pos + length


def _webm_duration(file) -> float | None:
    file.seek(0)
    data = file.read(READ_LIMIT)
    info_at = data.find(b"\x15\x49\xa9\x66")
    if info_at < 0:
        return None
    try:
        size, pos = _vint(data, info_at + 4)
        stop = min(pos + size, len(data))
        scale, duration = 1_000_000, None
        while pos < stop:
            element, pos = _vint(data, pos, keep_marker=True)
            length, pos = _vint(data, pos)
            payload = data[pos : pos + length]
            if element == 0x2AD7B1:
                scale = int.from_bytes(payload, "big") or scale
            elif element == 0x4489:
                duration = struct.unpack(">f" if length == 4 else ">d", payload)[0]
            pos += length
    except (ValueError, IndexError, struct.error):
        return None
    if duration is None or duration <= 0:
        return None
    return duration * scale / 1_000_000_000


def video_duration(file, fmt: str) -> float | None:
    """Durée en secondes d'une vidéo ou d'un audio « mp4 », « quicktime », « m4a » ou « webm »."""
    position = file.tell()
    try:
        if fmt in ("mp4", "quicktime", "m4a"):
            return _mp4_duration(file)
        if fmt == "webm":
            return _webm_duration(file)
        return None
    except (OSError, struct.error, IndexError):
        return None
    finally:
        file.seek(position)
