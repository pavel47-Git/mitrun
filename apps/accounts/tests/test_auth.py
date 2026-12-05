from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import LoginThrottle
from apps.core.forms import HONEYPOT_FIELD
from apps.core.models import AuditLog

User = get_user_model()
PASSWORD = "Sport!Douala2026"
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


def register_data(**extra):
    data = {
        "username": "arsene237",
        "email": "arsene@example.com",
        "phone": "657 31 88 72",
        "password": PASSWORD,
        "referral_code": "",
        "accept_terms": "on",
    }
    data.update(extra)
    return data


class RegisterTests(TestCase):
    url = reverse("accounts:register")

    def setUp(self):
        cache.clear()

    def test_page_and_modal_fragment(self):
        page = self.client.get(self.url)
        self.assertTemplateUsed(page, "accounts/register.html")
        fragment = self.client.get(self.url, **AJAX)
        self.assertTemplateUsed(fragment, "accounts/_register_panel.html")
        self.assertNotContains(fragment, "<html")
        self.assertContains(fragment, 'data-modal-size="split"')
        self.assertContains(fragment, "data-modal-form")

    def test_successful_registration(self):
        response = self.client.post(self.url, register_data())
        self.assertRedirects(response, reverse("accounts:dashboard"))
        user = User.objects.get(username="arsene237")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(user.role, User.Role.ATHLETE)
        self.assertIsNotNone(user.terms_accepted_at)
        self.assertEqual(user.terms_version, "2026-11")
        self.assertTrue(hasattr(user, "profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.REGISTER, actor=user).exists())

    def test_ajax_registration_returns_redirect_json(self):
        response = self.client.post(self.url, register_data(), **AJAX)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "redirect": reverse("accounts:dashboard")})

    def test_safe_next_is_honoured_and_external_next_ignored(self):
        response = self.client.post(self.url, register_data(next="/membres/x/"))
        self.assertRedirects(response, "/membres/x/", fetch_redirect_response=False)
        self.client.logout()
        response = self.client.post(
            self.url, register_data(username="autre", email="autre@example.com", next="https://evil.example/")
        )
        self.assertRedirects(response, reverse("accounts:dashboard"))

    def test_terms_must_be_accepted(self):
        data = register_data()
        data.pop("accept_terms")
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "approuver les conditions générales", status_code=400)
        self.assertFalse(User.objects.exists())

    def test_referral_code_links_the_sponsor(self):
        sponsor = User.objects.create_user("parrain", "parrain@example.com", PASSWORD)
        self.client.post(self.url, register_data(referral_code=sponsor.referral_code.lower()))
        self.assertEqual(User.objects.get(username="arsene237").referred_by, sponsor)

    def test_unknown_referral_code_is_rejected(self):
        response = self.client.post(self.url, register_data(referral_code="ZZZZZZZZ"))
        self.assertContains(response, "Ce code de parrainage n&#x27;existe pas.", status_code=400)

    def test_ref_link_prefills_the_code(self):
        sponsor = User.objects.create_user("parrain", "parrain@example.com", PASSWORD)
        response = self.client.get(f"{self.url}?ref={sponsor.referral_code}")
        self.assertContains(response, f'value="{sponsor.referral_code}"')
        # Le code est gardé en session si le visiteur revient plus tard.
        response = self.client.get(self.url)
        self.assertContains(response, f'value="{sponsor.referral_code}"')

    def test_duplicate_username_and_email_are_case_insensitive(self):
        User.objects.create_user("Arsene237", "ARSENE@example.com", PASSWORD)
        response = self.client.post(self.url, register_data())
        self.assertContains(response, "Ce pseudo est déjà pris.", status_code=400)
        self.assertContains(response, "Un compte existe déjà avec cette adresse e-mail.", status_code=400)

    def test_invalid_and_reserved_usernames(self):
        for username, message in (("ab", "3 à 30"), ("élodie", "3 à 30"), ("12345", "au moins une lettre"), ("admin", "réservé")):
            with self.subTest(username=username):
                response = self.client.post(self.url, register_data(username=username))
                self.assertContains(response, message, status_code=400)

    def test_weak_password_is_rejected(self):
        response = self.client.post(self.url, register_data(password="1234567"))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_honeypot_blocks_bots(self):
        response = self.client.post(self.url, register_data(**{HONEYPOT_FIELD: "spam"}))
        self.assertContains(response, "Envoi refusé.", status_code=400)
        self.assertFalse(User.objects.exists())

    @override_settings(MITRUN_RATE_LIMITS={"register": (2, 3600), "login": (100, 60)})
    def test_registrations_per_ip_are_limited(self):
        for index in range(2):
            self.client.post(self.url, register_data(username=f"membre{index}", email=f"m{index}@example.com"))
            self.client.logout()
        response = self.client.post(self.url, register_data(username="membre9", email="m9@example.com"))
        self.assertContains(response, "Trop d&#x27;inscriptions", status_code=400)
        self.assertEqual(User.objects.count(), 2)

    def test_member_is_redirected_away_from_register(self):
        user = User.objects.create_user("deja", "deja@example.com", PASSWORD)
        self.client.force_login(user)
        self.assertRedirects(self.client.get(self.url), reverse("accounts:dashboard"))


@override_settings(MITRUN_RATE_LIMITS={"login": (100, 60), "register": (10, 3600)})
class LoginTests(TestCase):
    url = reverse("accounts:login")

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("coachpaul", "paul@example.com", PASSWORD)

    def test_login_with_username(self):
        response = self.client.post(self.url, {"identifier": "CoachPaul", "password": PASSWORD})
        self.assertRedirects(response, reverse("accounts:dashboard"))
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.LOGIN, actor=self.user).exists())

    def test_login_with_email(self):
        response = self.client.post(self.url, {"identifier": "PAUL@example.com", "password": PASSWORD})
        self.assertRedirects(response, reverse("accounts:dashboard"))

    def test_wrong_password(self):
        response = self.client.post(self.url, {"identifier": "coachpaul", "password": "mauvais"})
        self.assertContains(response, "incorrect", status_code=400)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.LOGIN_FAILED).exists())

    def test_lockout_after_five_failures(self):
        for _ in range(5):
            self.client.post(self.url, {"identifier": "coachpaul", "password": "mauvais"})
        response = self.client.post(self.url, {"identifier": "coachpaul", "password": PASSWORD})
        self.assertContains(response, "bloqué", status_code=400)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.LOCKOUT).exists())

    def test_lock_expires_after_fifteen_minutes(self):
        for _ in range(5):
            self.client.post(self.url, {"identifier": "coachpaul", "password": "mauvais"})
        LoginThrottle.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
        response = self.client.post(self.url, {"identifier": "coachpaul", "password": PASSWORD})
        self.assertRedirects(response, reverse("accounts:dashboard"))
        self.assertFalse(LoginThrottle.objects.exists())

    def test_safe_redirect_to_next(self):
        response = self.client.post(self.url, {"identifier": "coachpaul", "password": PASSWORD, "next": "/membres/coachpaul/"})
        self.assertRedirects(response, "/membres/coachpaul/")

    def test_external_next_is_ignored(self):
        response = self.client.post(self.url, {"identifier": "coachpaul", "password": PASSWORD, "next": "//evil.example/"})
        self.assertRedirects(response, reverse("accounts:dashboard"))

    def test_inactive_member_cannot_log_in(self):
        self.user.is_active = False
        self.user.save()
        response = self.client.post(self.url, {"identifier": "coachpaul", "password": PASSWORD})
        self.assertEqual(response.status_code, 400)

    def test_ajax_login(self):
        response = self.client.post(self.url, {"identifier": "coachpaul", "password": PASSWORD, "next": "/"}, **AJAX)
        self.assertEqual(response.json(), {"ok": True, "redirect": "/"})
        fragment = self.client.post(self.url, {"identifier": "coachpaul", "password": "x"}, **AJAX)
        self.assertTemplateUsed(fragment, "accounts/_login_panel.html")

    @override_settings(MITRUN_RATE_LIMITS={"login": (2, 60), "register": (10, 3600)})
    def test_login_attempts_per_ip_are_limited(self):
        for _ in range(2):
            self.client.post(self.url, {"identifier": "x", "password": "y"})
        response = self.client.post(self.url, {"identifier": "x", "password": "y"})
        self.assertEqual(response.status_code, 429)


class LogoutAndDashboardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("membre", "membre@example.com", PASSWORD)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.LOGOUT).exists())

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('accounts:dashboard')}")

    def test_dashboard_shows_referral_link(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(response, self.user.referral_code)
        self.assertContains(response, f"/inscription/?ref={self.user.referral_code}")
        self.assertContains(response, 'Salut, membre<span class="hero__dot">.</span>')

    def test_header_shows_member_menu(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Se déconnecter")
        self.assertContains(response, 'data-auth="1"')

    def test_header_shows_auth_buttons_to_visitors(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Connexion")
        self.assertContains(response, "S'inscrire")
        self.assertContains(response, 'data-auth="0"')
