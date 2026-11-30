"""
Règles garanties par la base de données, identiques sous MySQL et SQLite.

MySQL n'accepte pas les index uniques conditionnels : la règle « un seul signalement ouvert
par membre et par contenu » s'appuie sur une colonne calculée (open_reporter), vide dès que
le signalement est traité. Les pages paginées ne passent plus de sous-requête limitée à MySQL.
"""
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.reports.models import Report

User = get_user_model()
PASSWORD = "Sport!Douala2026"


class DatabaseRulesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.awa = User.objects.create_user("awa", "awa@example.com", PASSWORD)
        self.brice = User.objects.create_user("brice", "brice@example.com", PASSWORD)

    def report(self, **extra):
        return Report.objects.create(
            reporter=self.awa,
            content_type=ContentType.objects.get_for_model(User),
            object_id=self.brice.pk,
            target_label="@brice",
            reason=Report.Reason.SPAM,
            **extra,
        )

    def test_only_one_open_report_per_member_and_target(self):
        first = self.report()
        first.refresh_from_db()
        self.assertEqual(first.open_reporter, self.awa.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.report()

    def test_a_handled_report_frees_the_rule(self):
        first = self.report()
        first.status = Report.Status.DISMISSED
        first.save()
        first.refresh_from_db()
        self.assertIsNone(first.open_reporter)
        self.report()  # un nouveau signalement ouvert est de nouveau possible
        self.assertEqual(Report.objects.filter(status=Report.Status.OPEN).count(), 1)

    def test_paginated_pages_work_for_a_signed_in_member(self):
        self.client.force_login(self.awa)
        for url in (
            reverse("profiles:members"),
            reverse("profiles:followers", args=["brice"]),
            reverse("communities:list"),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
