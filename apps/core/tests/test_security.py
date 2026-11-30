import io
import re

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.core.audit import audit
from apps.core.forms import HONEYPOT_FIELD, DesignDemoForm
from apps.core.models import AuditLog
from apps.core.ratelimit import hit, rate_limit
from apps.core.security import client_ip, safe_next_url
from apps.core.validators import detect_format, inspect_upload


def png_bytes(size=(4, 4)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (184, 255, 79)).save(buffer, format="PNG")
    return buffer.getvalue()


class SecurityHeadersTests(TestCase):
    def test_security_headers_are_present(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")
        self.assertEqual(response["Cross-Origin-Opener-Policy"], "same-origin")
        self.assertIn("microphone=(self)", response["Permissions-Policy"])
        self.assertEqual(response["X-Permitted-Cross-Domain-Policies"], "none")

    def test_csp_forbids_framing_and_inline_scripts(self):
        csp = self.client.get(reverse("core:home"))["Content-Security-Policy"]
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("object-src 'none'", csp)
        script_src = re.search(r"script-src ([^;]+)", csp).group(1)
        self.assertNotIn("unsafe-inline", script_src)
        self.assertNotIn("unsafe-eval", script_src)

    def test_csp_nonce_is_unique_and_matches_the_page(self):
        first = self.client.get(reverse("core:home"))
        second = self.client.get(reverse("core:home"))
        nonce_1 = re.search(r"'nonce-([^']+)'", first["Content-Security-Policy"]).group(1)
        nonce_2 = re.search(r"'nonce-([^']+)'", second["Content-Security-Policy"]).group(1)
        self.assertNotEqual(nonce_1, nonce_2)
        self.assertContains(first, f'nonce="{nonce_1}"')

    def test_session_and_csrf_cookies_are_httponly(self):
        from django.conf import settings

        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CSRF_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")


class SafeRedirectTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_internal_paths_are_allowed(self):
        request = self.factory.get("/")
        self.assertEqual(safe_next_url(request, "/coachs/?page=2"), "/coachs/?page=2")

    def test_external_and_dangerous_urls_fall_back(self):
        request = self.factory.get("/")
        for url in ("https://evil.example/", "//evil.example/", "javascript:alert(1)", "", None):
            with self.subTest(url=url):
                self.assertEqual(safe_next_url(request, url, "/accueil/"), "/accueil/")


class ClientIpTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_forwarded_header_is_ignored_by_default(self):
        request = self.factory.get("/", REMOTE_ADDR="10.0.0.5", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(client_ip(request), "10.0.0.5")

    @override_settings(MITRUN_TRUST_X_FORWARDED_FOR=True)
    def test_forwarded_header_is_used_behind_a_trusted_proxy(self):
        request = self.factory.get("/", REMOTE_ADDR="10.0.0.5", HTTP_X_FORWARDED_FOR="1.2.3.4, 10.0.0.1")
        self.assertEqual(client_ip(request), "1.2.3.4")


@override_settings(MITRUN_RATE_LIMITS={"test": (3, 60)})
class RateLimitTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.factory = RequestFactory()

    def test_hit_blocks_after_the_limit(self):
        results = [hit("test", "ip1") for _ in range(4)]
        self.assertEqual(results, [True, True, True, False])
        self.assertTrue(hit("test", "ip2"))

    def test_decorator_returns_429_with_retry_after(self):
        @rate_limit("test")
        def view(request):
            return HttpResponse("ok")

        for _ in range(3):
            request = self.factory.post("/", REMOTE_ADDR="10.1.1.1")
            self.assertEqual(view(request).status_code, 200)
        request = self.factory.post("/", REMOTE_ADDR="10.1.1.1", HTTP_ACCEPT="application/json")
        response = view(request)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "60")

    def test_get_requests_are_not_counted_by_default(self):
        @rate_limit("test")
        def view(request):
            return HttpResponse("ok")

        for _ in range(6):
            self.assertEqual(view(self.factory.get("/", REMOTE_ADDR="10.2.2.2")).status_code, 200)


class HoneypotTests(SimpleTestCase):
    def valid_data(self, **extra):
        data = {
            "name": "Arsène",
            "email": "arsene@example.com",
            "sport": "football",
            "city": "douala",
            "message": "Bonjour",
            "accept": "on",
        }
        data.update(extra)
        return data

    def test_human_submission_is_accepted(self):
        self.assertTrue(DesignDemoForm(self.valid_data()).is_valid())

    def test_filled_honeypot_is_rejected(self):
        form = DesignDemoForm(self.valid_data(**{HONEYPOT_FIELD: "http://spam.example"}))
        self.assertFalse(form.is_valid())
        self.assertTrue(form.is_bot_submission())


class FileSignatureTests(SimpleTestCase):
    def test_real_png_is_accepted(self):
        upload = SimpleUploadedFile("photo.png", png_bytes(), content_type="image/png")
        self.assertEqual(inspect_upload(upload, "image"), ("image", "png"))

    def test_fake_jpg_is_rejected(self):
        upload = SimpleUploadedFile("photo.jpg", b"<?php echo 'piege'; ?>", content_type="image/jpeg")
        with self.assertRaises(ValidationError) as ctx:
            inspect_upload(upload, "image")
        self.assertEqual(ctx.exception.code, "invalid_signature")

    def test_extension_must_match_content(self):
        upload = SimpleUploadedFile("photo.jpg", png_bytes(), content_type="image/jpeg")
        with self.assertRaises(ValidationError) as ctx:
            inspect_upload(upload, "image")
        self.assertEqual(ctx.exception.code, "extension_mismatch")

    def test_corrupted_image_is_rejected(self):
        broken = png_bytes()[:20]
        upload = SimpleUploadedFile("photo.png", broken, content_type="image/png")
        with self.assertRaises(ValidationError) as ctx:
            inspect_upload(upload, "image")
        self.assertEqual(ctx.exception.code, "invalid_image")

    def test_size_limit_is_enforced(self):
        upload = SimpleUploadedFile("doc.pdf", b"%PDF-1.7\n" + b"0" * 2048, content_type="application/pdf")
        with self.assertRaises(ValidationError) as ctx:
            inspect_upload(upload, "pdf", max_bytes=1024)
        self.assertEqual(ctx.exception.code, "too_large")

    def test_pdf_is_not_accepted_as_image(self):
        upload = SimpleUploadedFile("doc.pdf", b"%PDF-1.7\nabc", content_type="application/pdf")
        with self.assertRaises(ValidationError):
            inspect_upload(upload, "image")
        self.assertEqual(inspect_upload(upload, ("image", "pdf")), ("pdf", "pdf"))

    def test_format_detection(self):
        self.assertEqual(detect_format(b"\x1a\x45\xdf\xa3" + b"\x00" * 20), "webm")
        self.assertEqual(detect_format(b"OggS" + b"\x00" * 20), "ogg")
        self.assertEqual(detect_format(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 8), "mp4")
        self.assertEqual(detect_format(b"\x00\x00\x00\x14ftypqt  " + b"\x00" * 8), "quicktime")
        self.assertIsNone(detect_format(b"<svg xmlns='http://www.w3.org/2000/svg'>"))


class AuditTests(TestCase):
    def test_audit_entry_records_actor_target_and_ip(self):
        user = get_user_model().objects.create_user("auditeur", "audit@example.com", "MotDePasse!2026")
        request = RequestFactory().post("/", REMOTE_ADDR="192.168.1.20", HTTP_USER_AGENT="Testeur")
        request.user = user
        entry = audit(AuditLog.Action.UPDATE, request=request, target=user, message="Profil modifié", champ="bio")
        self.assertEqual(entry.actor, user)
        self.assertEqual(entry.target_type, "accounts.user")
        self.assertEqual(entry.target_id, str(user.pk))
        self.assertEqual(entry.ip_address, "192.168.1.20")
        self.assertEqual(entry.user_agent, "Testeur")
        self.assertEqual(entry.metadata, {"champ": "bio"})
