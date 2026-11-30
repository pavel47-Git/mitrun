import shutil
import tempfile
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core import demo
from apps.finance.models import LedgerEntry, Receipt, ReferralReward, VerificationRequest
from apps.marketplace.models import Order
from apps.payments.models import Payment
from apps.posts.models import Post
from apps.professional_profiles.models import ProfessionalApplication
from apps.reports.models import Report

User = get_user_model()
MEDIA = tempfile.mkdtemp(prefix="mitrun-demo-")


@override_settings(MEDIA_ROOT=MEDIA, DEBUG=True)
class DemoDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cache.clear()
        call_command("mitrun_demo", stdout=StringIO())

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def test_accounts_and_pros(self):
        team = User.objects.get(username=demo.TEAM_USERNAME)
        self.assertTrue(team.is_staff and team.is_superuser)
        self.assertTrue(team.check_password(demo.DEFAULT_PASSWORD))
        self.assertEqual(ProfessionalApplication.objects.filter(status="approved").count(), 5)
        self.assertEqual(ProfessionalApplication.objects.filter(status="pending").count(), 1)
        self.assertTrue(all(user.terms_version for user in User.objects.all()))

    def test_payments_flow_through_the_real_services(self):
        succeeded = Payment.objects.filter(status=Payment.Status.SUCCEEDED)
        self.assertGreaterEqual(succeeded.count(), 8)
        self.assertEqual(Receipt.objects.count(), succeeded.count())
        self.assertEqual(LedgerEntry.objects.count(), succeeded.count())
        reward = ReferralReward.objects.get()
        self.assertEqual(reward.sponsor.username, "arsene237")
        self.assertEqual(Order.objects.get().status, Order.Status.SHIPPED)
        self.assertEqual(VerificationRequest.objects.filter(status="pending").count(), 1)

    def test_back_office_has_work_waiting(self):
        self.assertEqual(Report.objects.filter(status=Report.Status.OPEN).count(), 2)
        self.client.force_login(User.objects.get(username=demo.TEAM_USERNAME))
        response = self.client.get(reverse("backoffice:dashboard"))
        todo = {item["key"]: item["count"] for item in response.context["todo"]}
        self.assertEqual(todo, {"pro": 1, "badges": 1, "reports": 1, "contact": 1})

    def test_public_pages_show_the_demo(self):
        self.assertGreaterEqual(Post.objects.count(), 6)
        for url in (reverse("core:home"), reverse("profiles:coach_list"), reverse("posts:feed"), reverse("core:search") + "?q=semi"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get(reverse("core:search"), {"q": "Volt"}), "Volt 42")

    def test_second_run_changes_nothing(self):
        before = User.objects.count()
        out = StringIO()
        call_command("mitrun_demo", stdout=out)
        self.assertIn("déjà chargées", out.getvalue())
        self.assertEqual(User.objects.count(), before)


class DemoCommandGuardTests(TestCase):
    @override_settings(DEBUG=False)
    def test_refused_in_production(self):
        with self.assertRaises(CommandError):
            call_command("mitrun_demo", stdout=StringIO())
        self.assertFalse(User.objects.exists())

    @override_settings(DEBUG=True)
    def test_short_password_refused(self):
        with self.assertRaises(CommandError):
            call_command("mitrun_demo", "--mot-de-passe", "court", stdout=StringIO())
