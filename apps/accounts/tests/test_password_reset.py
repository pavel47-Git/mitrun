import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import LoginThrottle
from apps.core.models import AuditLog

User = get_user_model()
OLD = "Sport!Douala2026"
NEW = "Nouveau!Wouri2027"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("paul", "paul@example.com", OLD)

    def request_link(self, email="paul@example.com"):
        return self.client.post(reverse("accounts:password_reset"), {"email": email})

    def link_from_mail(self):
        return re.search(r"https?://[^/]+(/mot-de-passe/nouveau/[^\s\"]+/)", mail.outbox[-1].body).group(1)

    def test_login_window_offers_the_link(self):
        self.assertContains(self.client.get(reverse("accounts:login")), reverse("accounts:password_reset"))

    def test_known_address_receives_a_link(self):
        response = self.request_link("PAUL@example.com")
        self.assertRedirects(response, reverse("accounts:password_reset_sent"))
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["paul@example.com"])
        self.assertIn("nouveau mot de passe", message.subject)
        self.assertIn("/mot-de-passe/nouveau/", message.body)
        self.assertEqual(len(message.alternatives), 1)  # version HTML

    def test_unknown_address_gets_the_same_answer_and_no_mail(self):
        response = self.request_link("inconnu@example.com")
        self.assertRedirects(response, reverse("accounts:password_reset_sent"))
        self.assertEqual(mail.outbox, [])

    def test_full_reset_flow(self):
        LoginThrottle.objects.create(identifier="paul", failures=5)
        self.request_link()
        link = self.link_from_mail()
        form_page = self.client.get(link, follow=True)
        self.assertContains(form_page, "Nouveau mot de passe")
        set_url = form_page.redirect_chain[-1][0]
        response = self.client.post(set_url, {"new_password1": NEW, "new_password2": NEW})
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        self.assertFalse(LoginThrottle.objects.filter(identifier="paul").exists())
        self.assertTrue(AuditLog.objects.filter(target_id=str(self.user.pk), message="Mot de passe réinitialisé").exists())
        # Le lien ne sert qu'une fois.
        again = self.client.get(link, follow=True)
        self.assertContains(again, "Lien expiré")

    def test_passwords_must_match_and_be_strong(self):
        self.request_link()
        set_url = self.client.get(self.link_from_mail(), follow=True).redirect_chain[-1][0]
        mismatch = self.client.post(set_url, {"new_password1": NEW, "new_password2": NEW + "x"})
        self.assertContains(mismatch, "ne sont pas identiques")
        weak = self.client.post(set_url, {"new_password1": "123", "new_password2": "123"})
        self.assertEqual(weak.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD))

    def test_requests_are_rate_limited(self):
        for _ in range(5):
            self.request_link("inconnu@example.com")
        self.assertEqual(self.request_link("inconnu@example.com").status_code, 429)
