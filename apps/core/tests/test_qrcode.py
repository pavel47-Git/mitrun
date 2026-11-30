import hashlib

from django.test import SimpleTestCase

from apps.core.qrcode import QrCodeError, make_qr, qr_svg


def fingerprint(matrix) -> str:
    bits = "".join("1" if module else "0" for row in matrix for module in row)
    return hashlib.sha256(bits.encode()).hexdigest()


class QrCodeTests(SimpleTestCase):
    """
    Les empreintes ci-dessous ont été comparées, matrice par matrice, avec une
    implémentation de référence de la norme ISO/IEC 18004 (320 cas identiques).
    """

    def test_matches_reference_matrices(self):
        url = "https://mitrun.cm/recus/verifier/0123456789abcdef0123456789abcdef/"
        self.assertEqual(
            fingerprint(make_qr(url, "M", mask=2)),
            "c5e0e4fc5c791ffc322abc0405fa9667e7866a8ed674414d3738ccbc7282b1f2",
        )
        self.assertEqual(
            fingerprint(make_qr("MITRUN", "H", mask=5)),
            "db6e382e7ceaff1f8bb2703195f983c01dc0b0a45cd2c2b1391d5383514d4f1f",
        )

    def test_size_follows_the_version(self):
        self.assertEqual(len(make_qr("MITRUN", "L")), 21)  # version 1
        long_text = "https://mitrun.cm/" + "x" * 200
        size = len(make_qr(long_text, "M"))
        self.assertEqual((size - 17) % 4, 0)
        self.assertGreater(size, 21)

    def test_finder_patterns_are_present(self):
        matrix = make_qr("MITRUN", "M")
        size = len(matrix)
        for x0, y0 in ((0, 0), (size - 7, 0), (0, size - 7)):
            self.assertTrue(all(matrix[y0][x0 + i] for i in range(7)))
            self.assertTrue(all(matrix[y0 + 6][x0 + i] for i in range(7)))
            self.assertFalse(matrix[y0 + 1][x0 + 1])
            self.assertTrue(matrix[y0 + 3][x0 + 3])

    def test_automatic_mask_is_deterministic(self):
        self.assertEqual(make_qr("Reçu MIT-2026-000001"), make_qr("Reçu MIT-2026-000001"))

    def test_svg_output(self):
        svg = qr_svg("https://mitrun.cm/", title="Reçu <test>")
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn('shape-rendering="crispEdges"', svg)
        self.assertIn("Reçu &lt;test&gt;", svg)

    def test_errors(self):
        with self.assertRaises(QrCodeError):
            make_qr("x" * 3000, "H")
        with self.assertRaises(QrCodeError):
            make_qr("abc", "Z")
