from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.accounts.referral import REFERRAL_ALPHABET, REFERRAL_CODE_LENGTH, normalize_referral_code


class UserModelTests(TestCase):
    def setUp(self):
        self.User = get_user_model()

    def create(self, username, email=None):
        return self.User.objects.create_user(username, email or f"{username}@example.com", "MotDePasse!2026")

    def test_custom_user_model_is_active(self):
        self.assertEqual(self.User._meta.label, "accounts.User")

    def test_referral_code_is_generated(self):
        user = self.create("sportif")
        self.assertEqual(len(user.referral_code), REFERRAL_CODE_LENGTH)
        self.assertTrue(set(user.referral_code) <= set(REFERRAL_ALPHABET))

    def test_referral_codes_are_unique(self):
        codes = {self.create(f"membre{i}").referral_code for i in range(25)}
        self.assertEqual(len(codes), 25)

    def test_referral_code_is_stable_across_saves(self):
        user = self.create("stable")
        code = user.referral_code
        user.phone = "657318872"
        user.save()
        user.refresh_from_db()
        self.assertEqual(user.referral_code, code)

    def test_new_member_is_an_athlete_in_personal_mode(self):
        user = self.create("athlete")
        self.assertEqual(user.role, self.User.Role.ATHLETE)
        self.assertTrue(user.is_personal_mode)

    def test_email_is_lowercased_and_unique(self):
        user = self.create("casse", "Arsene@Example.COM")
        self.assertEqual(user.email, "arsene@example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create("doublon", "ARSENE@example.com")

    def test_sponsor_link(self):
        sponsor = self.create("parrain")
        child = self.create("filleul")
        child.referred_by = sponsor
        child.save()
        self.assertEqual(list(sponsor.referrals.all()), [child])

    def test_superuser_creation(self):
        admin = self.User.objects.create_superuser("chef", "chef@example.com", "MotDePasse!2026")
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.referral_code)

    def test_normalize_referral_code(self):
        self.assertEqual(normalize_referral_code("  ab3k9mqz "), "AB3K9MQZ")
        self.assertEqual(normalize_referral_code(None), "")
