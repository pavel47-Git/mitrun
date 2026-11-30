"""
Générateur de QR codes intégré (norme ISO/IEC 18004), sans dépendance.

Encodage en mode octets (UTF-8), niveaux de correction L, M, Q, H,
versions 1 à 40, choix automatique du masque par calcul de pénalité.

    matrix = make_qr("https://mitrun.cm/recus/verifier/…", ecc="M")
    svg = qr_svg("https://…")          # chaîne SVG prête à insérer
"""

from functools import lru_cache

ECC_FORMAT_BITS = {"L": 1, "M": 0, "Q": 3, "H": 2}
ECC_INDEX = {"L": 0, "M": 1, "Q": 2, "H": 3}

# Nombre d'octets de correction par bloc, par niveau puis par version (index 0 inutilisé).
ECC_CODEWORDS_PER_BLOCK = (
    (-1, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
    (-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28),
    (-1, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30, 28, 30, 30, 30, 30, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
    (-1, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28, 30, 24, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
)

# Nombre de blocs de correction, par niveau puis par version.
NUM_ERROR_CORRECTION_BLOCKS = (
    (-1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25),
    (-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49),
    (-1, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20, 23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43, 45, 48, 51, 53, 56, 59, 62, 65, 68),
    (-1, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25, 25, 34, 30, 32, 35, 37, 40, 42, 45, 48, 51, 54, 57, 60, 63, 66, 70, 74, 77, 81),
)

PENALTY_N1, PENALTY_N2, PENALTY_N3, PENALTY_N4 = 3, 3, 40, 10


class QrCodeError(ValueError):
    pass


# --- Arithmétique de Reed-Solomon sur GF(256) --------------------------------------


def _gf_multiply(x: int, y: int) -> int:
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


@lru_cache(maxsize=64)
def _rs_divisor(degree: int) -> tuple[int, ...]:
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _gf_multiply(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _gf_multiply(root, 0x02)
    return tuple(result)


def _rs_remainder(data: list[int], divisor: tuple[int, ...]) -> list[int]:
    result = [0] * len(divisor)
    for byte in data:
        factor = byte ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_multiply(coef, factor)
    return result


# --- Capacités --------------------------------------------------------------------


def _num_raw_data_modules(version: int) -> int:
    result = (16 * version + 128) * version + 64
    if version >= 2:
        num_align = version // 7 + 2
        result -= (25 * num_align - 10) * num_align - 55
        if version >= 7:
            result -= 36
    return result


def _num_data_codewords(version: int, ecc: str) -> int:
    index = ECC_INDEX[ecc]
    return (
        _num_raw_data_modules(version) // 8
        - ECC_CODEWORDS_PER_BLOCK[index][version] * NUM_ERROR_CORRECTION_BLOCKS[index][version]
    )


def _char_count_bits(version: int) -> int:
    return 8 if version <= 9 else 16


def _alignment_positions(version: int) -> list[int]:
    if version == 1:
        return []
    size = version * 4 + 17
    num_align = version // 7 + 2
    step = (version * 8 + num_align * 3 + 5) // (num_align * 4 - 4) * 2
    result = [size - 7 - i * step for i in range(num_align - 1)] + [6]
    return list(reversed(result))


# --- Construction de la matrice ----------------------------------------------------------


class _Matrix:
    def __init__(self, version: int):
        self.version = version
        self.size = version * 4 + 17
        self.modules = [[False] * self.size for _ in range(self.size)]
        self.is_function = [[False] * self.size for _ in range(self.size)]

    def set_function(self, x: int, y: int, dark: bool) -> None:
        self.modules[y][x] = dark
        self.is_function[y][x] = True

    def draw_function_patterns(self) -> None:
        size = self.size
        for i in range(size):
            self.set_function(6, i, i % 2 == 0)
            self.set_function(i, 6, i % 2 == 0)
        self._draw_finder(3, 3)
        self._draw_finder(size - 4, 3)
        self._draw_finder(3, size - 4)
        positions = _alignment_positions(self.version)
        count = len(positions)
        for i in range(count):
            for j in range(count):
                if (i == 0 and j == 0) or (i == 0 and j == count - 1) or (i == count - 1 and j == 0):
                    continue
                self._draw_alignment(positions[i], positions[j])
        self.draw_format_bits("M", 0)
        self._draw_version()

    def _draw_finder(self, x: int, y: int) -> None:
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                xx, yy = x + dx, y + dy
                if 0 <= xx < self.size and 0 <= yy < self.size:
                    distance = max(abs(dx), abs(dy))
                    self.set_function(xx, yy, distance not in (2, 4))

    def _draw_alignment(self, x: int, y: int) -> None:
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                self.set_function(x + dx, y + dy, max(abs(dx), abs(dy)) != 1)

    def draw_format_bits(self, ecc: str, mask: int) -> None:
        data = ECC_FORMAT_BITS[ecc] << 3 | mask
        remainder = data
        for _ in range(10):
            remainder = (remainder << 1) ^ ((remainder >> 9) * 0x537)
        bits = (data << 10 | remainder) ^ 0x5412
        bit = lambda i: ((bits >> i) & 1) != 0  # noqa: E731
        size = self.size
        for i in range(0, 6):
            self.set_function(8, i, bit(i))
        self.set_function(8, 7, bit(6))
        self.set_function(8, 8, bit(7))
        self.set_function(7, 8, bit(8))
        for i in range(9, 15):
            self.set_function(14 - i, 8, bit(i))
        for i in range(0, 8):
            self.set_function(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.set_function(8, size - 15 + i, bit(i))
        self.set_function(8, size - 8, True)

    def _draw_version(self) -> None:
        if self.version < 7:
            return
        remainder = self.version
        for _ in range(12):
            remainder = (remainder << 1) ^ ((remainder >> 11) * 0x1F25)
        bits = self.version << 12 | remainder
        for i in range(18):
            dark = ((bits >> i) & 1) != 0
            a = self.size - 11 + i % 3
            b = i // 3
            self.set_function(a, b, dark)
            self.set_function(b, a, dark)

    def draw_codewords(self, data: list[int]) -> None:
        index = 0
        total_bits = len(data) * 8
        right = self.size - 1
        while right >= 1:
            if right == 6:
                right = 5
            for vertical in range(self.size):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = self.size - 1 - vertical if upward else vertical
                    if not self.is_function[y][x] and index < total_bits:
                        self.modules[y][x] = ((data[index >> 3] >> (7 - (index & 7))) & 1) != 0
                        index += 1
            right -= 2

    def apply_mask(self, mask: int) -> None:
        for y in range(self.size):
            for x in range(self.size):
                if self.is_function[y][x]:
                    continue
                if mask == 0:
                    invert = (x + y) % 2 == 0
                elif mask == 1:
                    invert = y % 2 == 0
                elif mask == 2:
                    invert = x % 3 == 0
                elif mask == 3:
                    invert = (x + y) % 3 == 0
                elif mask == 4:
                    invert = (x // 3 + y // 2) % 2 == 0
                elif mask == 5:
                    invert = x * y % 2 + x * y % 3 == 0
                elif mask == 6:
                    invert = (x * y % 2 + x * y % 3) % 2 == 0
                else:
                    invert = ((x + y) % 2 + x * y % 3) % 2 == 0
                if invert:
                    self.modules[y][x] = not self.modules[y][x]

    def penalty(self) -> int:
        size = self.size
        modules = self.modules
        score = 0
        lines = [row[:] for row in modules] + [[modules[y][x] for y in range(size)] for x in range(size)]
        pattern_a = [True, False, True, True, True, False, True, False, False, False, False]
        pattern_b = pattern_a[::-1]
        for line in lines:
            # N1 : suites de 5 modules identiques ou plus.
            run_color, run_length = line[0], 1
            for value in line[1:]:
                if value == run_color:
                    run_length += 1
                else:
                    if run_length >= 5:
                        score += PENALTY_N1 + (run_length - 5)
                    run_color, run_length = value, 1
            if run_length >= 5:
                score += PENALTY_N1 + (run_length - 5)
            # N3 : motifs ressemblant aux repères de position.
            for start in range(size - 10):
                window = line[start:start + 11]
                if window == pattern_a or window == pattern_b:
                    score += PENALTY_N3
        # N2 : blocs 2 × 2 de même couleur.
        for y in range(size - 1):
            for x in range(size - 1):
                color = modules[y][x]
                if color == modules[y][x + 1] == modules[y + 1][x] == modules[y + 1][x + 1]:
                    score += PENALTY_N2
        # N4 : équilibre entre modules sombres et clairs.
        dark = sum(sum(1 for value in row if value) for row in modules)
        total = size * size
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        score += max(0, k) * PENALTY_N4
        return score


def _encode_data(payload: bytes, ecc: str, min_version: int = 1) -> tuple[int, list[int]]:
    for version in range(min_version, 41):
        capacity_bits = _num_data_codewords(version, ecc) * 8
        needed = 4 + _char_count_bits(version) + 8 * len(payload)
        if needed <= capacity_bits:
            break
    else:
        raise QrCodeError("Texte trop long pour un QR code.")

    bits: list[int] = []

    def append(value: int, length: int) -> None:
        bits.extend((value >> i) & 1 for i in reversed(range(length)))

    append(0b0100, 4)
    append(len(payload), _char_count_bits(version))
    for byte in payload:
        append(byte, 8)
    append(0, min(4, capacity_bits - len(bits)))
    append(0, -len(bits) % 8)
    pad = 0xEC
    while len(bits) < capacity_bits:
        append(pad, 8)
        pad ^= 0xEC ^ 0x11

    codewords = [0] * (len(bits) // 8)
    for i, bit in enumerate(bits):
        codewords[i >> 3] |= bit << (7 - (i & 7))
    return version, codewords


def _add_ecc_and_interleave(data: list[int], version: int, ecc: str) -> list[int]:
    index = ECC_INDEX[ecc]
    num_blocks = NUM_ERROR_CORRECTION_BLOCKS[index][version]
    block_ecc_len = ECC_CODEWORDS_PER_BLOCK[index][version]
    raw_codewords = _num_raw_data_modules(version) // 8
    num_short_blocks = num_blocks - raw_codewords % num_blocks
    short_block_len = raw_codewords // num_blocks

    divisor = _rs_divisor(block_ecc_len)
    blocks = []
    k = 0
    for i in range(num_blocks):
        length = short_block_len - block_ecc_len + (0 if i < num_short_blocks else 1)
        block = data[k:k + length]
        k += length
        ecc_bytes = _rs_remainder(block, divisor)
        if i < num_short_blocks:
            block = block + [0]
        blocks.append(block + ecc_bytes)

    result = []
    for i in range(len(blocks[0])):
        for j, block in enumerate(blocks):
            if i != short_block_len - block_ecc_len or j >= num_short_blocks:
                result.append(block[i])
    return result


def make_qr(text: str, ecc: str = "M", mask: int | None = None, min_version: int = 1) -> list[list[bool]]:
    """Renvoie la matrice du QR code (True = module sombre), sans marge."""
    ecc = ecc.upper()
    if ecc not in ECC_FORMAT_BITS:
        raise QrCodeError("Niveau de correction inconnu (L, M, Q ou H).")
    version, data = _encode_data(text.encode("utf-8"), ecc, min_version)
    codewords = _add_ecc_and_interleave(data, version, ecc)

    matrix = _Matrix(version)
    matrix.draw_function_patterns()
    matrix.draw_codewords(codewords)

    if mask is None:
        best_mask, best_score = 0, None
        for candidate in range(8):
            matrix.apply_mask(candidate)
            matrix.draw_format_bits(ecc, candidate)
            score = matrix.penalty()
            if best_score is None or score < best_score:
                best_mask, best_score = candidate, score
            matrix.apply_mask(candidate)
        mask = best_mask
    matrix.apply_mask(mask)
    matrix.draw_format_bits(ecc, mask)
    return matrix.modules


def qr_svg(text: str, ecc: str = "M", border: int = 4, dark: str = "#050505", light: str = "#ffffff",
           title: str = "QR code") -> str:
    """QR code au format SVG (un seul chemin, mise à l'échelle libre)."""
    from django.utils.html import escape

    modules = make_qr(text, ecc)
    size = len(modules)
    total = size + border * 2
    parts = []
    for y, row in enumerate(modules):
        for x, value in enumerate(row):
            if value:
                parts.append(f"M{x + border},{y + border}h1v1h-1z")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'shape-rendering="crispEdges" role="img" aria-label="{escape(title)}">'
        f'<rect width="100%" height="100%" fill="{escape(light)}"/>'
        f'<path d="{"".join(parts)}" fill="{escape(dark)}"/></svg>'
    )
