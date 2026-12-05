import io
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.backoffice import overview
from apps.backoffice.deletion import deletion_plan
from apps.backoffice.registry import all_sections, get_section
from apps.core.assets import asset_url
from apps.core.models import AuditLog, ContactMessage, SiteAsset
from apps.events.models import SportEvent
from apps.finance.models import PlatformSettings
from apps.marketplace.models import Category
from apps.payments.models import Payment
from apps.payments.services import choose_method, complete_payment, create_payment
from apps.posts.models import Comment, Post
from apps.professional_profiles.models import CoachProfile, ProfessionalApplication
from apps.professional_profiles.tests.test_pro import coach_data
from apps.reports.models import Report
from apps.reports.services import file_report

User = get_user_model()
PASSWORD = "Sport!Douala2026"
MEDIA = tempfile.mkdtemp(prefix="mitrun-backoffice-")

SPEC_SECTIONS = {
    "membres", "profils", "demandes-pro", "profils-coachs", "communautes", "signalements", "messages-contact",
    "publications", "commentaires", "stories", "evenements", "espaces", "reservations", "offres", "souscriptions",
    "boutiques", "produits", "categories", "commandes", "paiements", "grand-livre", "boosters", "badges-verifie",
    "parrainages", "recus", "bannieres", "visuels", "a-la-une", "journal",
}
# Ajoutée après le cahier des charges : les événements placés à la main sur l'accueil.
EXTRA_SECTIONS = {"evenements-accueil", "cotisations", "auteurs"}
READ_ONLY = {"paiements", "grand-livre", "recus", "journal", "cotisations"}


def image_file(name="visuel.jpg", size=(800, 500)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (184, 255, 79)).save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def paid(payer, amount=10000):
    payment = create_payment(payer=payer, purpose=Payment.Purpose.ORDER, amount=amount, description="Achat de test")
    choose_method(payment, "mtn", "657318872")
    return complete_payment(payment, "success")


class BackofficeBase(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.member = User.objects.create_user("sportif", "sportif@example.com", PASSWORD)
        self.client.force_login(self.staff)

    def last_audit(self):
        return AuditLog.objects.order_by("-id").first()


class RegistryTests(TestCase):
    def test_the_29_sections_of_the_spec_plus_extras(self):
        keys = {section.key for section in all_sections()}
        self.assertEqual(len(keys), 32)
        self.assertEqual(keys, SPEC_SECTIONS | EXTRA_SECTIONS)

    def test_money_and_journal_are_read_only(self):
        for key in READ_ONLY:
            section = get_section(key)
            self.assertFalse(section.can_create or section.can_edit or section.can_delete, key)


@override_settings(MEDIA_ROOT=MEDIA)
class AccessTests(BackofficeBase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def test_pages_are_reserved_to_the_team(self):
        urls = [
            reverse("backoffice:dashboard"), reverse("backoffice:pilotage"), reverse("backoffice:moderation"),
            reverse("backoffice:settings"), reverse("backoffice:visuals"), reverse("backoffice:list", args=["membres"]),
        ]
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 302, url)
        self.client.force_login(self.member)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.client.force_login(self.staff)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_member_cannot_post_actions(self):
        self.client.force_login(self.member)
        response = self.client.post(reverse("backoffice:action", args=["membres", self.staff.pk, "desactiver"]))
        self.assertEqual(response.status_code, 403)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.is_active)

    def test_every_section_lists_searches_and_opens_its_items(self):
        post = Post.objects.create(author=self.member, text="Footing au Wouri")
        Comment.objects.create(post=post, author=self.staff, text="Bravo")
        ContactMessage.objects.create(name="Awa", email="awa@example.com", message="Bonjour")
        paid(self.member)
        Category.objects.create(name="Ballons", slug="ballons-test")
        for section in all_sections():
            url = reverse("backoffice:list", args=[section.key])
            response = self.client.get(url, {"q": "a", "periode": "30"})
            if section.page_url:
                continue
            self.assertEqual(response.status_code, 200, section.key)
            obj = section.base_queryset().first()
            if obj is not None:
                detail = self.client.get(reverse("backoffice:detail", args=[section.key, obj.pk]))
                self.assertEqual(detail.status_code, 200, section.key)
                if section.can_edit:
                    edit = self.client.get(reverse("backoffice:edit", args=[section.key, obj.pk]))
                    self.assertEqual(edit.status_code, 200, section.key)
            if section.can_create:
                self.assertEqual(self.client.get(reverse("backoffice:create", args=[section.key])).status_code, 200, section.key)

    def test_read_only_sections_refuse_changes(self):
        payment = paid(self.member)
        self.assertEqual(self.client.get(reverse("backoffice:edit", args=["paiements", payment.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("backoffice:delete", args=["paiements", payment.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("backoffice:create", args=["journal"])).status_code, 404)
        response = self.client.get(reverse("backoffice:list", args=["paiements"]))
        self.assertContains(response, "Lecture seule")
        self.assertNotContains(response, reverse("backoffice:create", args=["paiements"]))

    def test_header_menu_links_to_the_back_office_for_the_team_only(self):
        self.assertContains(self.client.get(reverse("core:home")), reverse("backoffice:dashboard"))
        self.client.force_login(self.member)
        self.assertNotContains(self.client.get(reverse("core:home")), reverse("backoffice:dashboard"))


class ListTests(BackofficeBase):
    def test_search_filter_and_pagination(self):
        for index in range(30):
            User.objects.create_user(f"runner{index:02d}", f"runner{index}@example.com", PASSWORD, is_active=index % 2 == 0)
        url = reverse("backoffice:list", args=["membres"])
        response = self.client.get(url, {"q": "runner"})
        self.assertEqual(response.context["total"], 30)
        self.assertEqual(len(response.context["rows"]), 25)
        self.assertTrue(response.context["next_query"].startswith("?"))
        self.assertIn("q=runner", response.context["next_query"])
        second = self.client.get(url, {"q": "runner", "page": 2})
        self.assertEqual(len(second.context["rows"]), 5)
        inactive = self.client.get(url, {"q": "runner", "is_active": "0"})
        self.assertEqual(inactive.context["total"], 15)
        both_words = self.client.get(url, {"q": "runner 07"})
        self.assertEqual(both_words.context["total"], 1)

    def test_unknown_filter_values_are_ignored(self):
        response = self.client.get(reverse("backoffice:list", args=["membres"]), {"role": "pirate", "is_active": "peut-être"})
        self.assertEqual(response.context["total"], User.objects.count())

    def test_unknown_section_is_404(self):
        self.assertEqual(self.client.get(reverse("backoffice:list", args=["inconnue"])).status_code, 404)


class CrudAndAuditTests(BackofficeBase):
    def test_create_member_with_password(self):
        response = self.client.post(
            reverse("backoffice:create", args=["membres"]),
            {"username": "nouveau", "email": "Nouveau@Example.com", "password": PASSWORD, "role": "athlete",
             "is_active": "on", "is_staff": "on"},
        )
        member = User.objects.get(username="nouveau")
        self.assertRedirects(response, reverse("backoffice:detail", args=["membres", member.pk]))
        self.assertTrue(member.check_password(PASSWORD))
        self.assertEqual(member.email, "nouveau@example.com")
        self.assertFalse(member.is_staff, "Seul un super-administrateur donne l'accès équipe.")
        entry = self.last_audit()
        self.assertEqual(entry.action, AuditLog.Action.CREATE)
        self.assertEqual(entry.actor, self.staff)
        self.assertIn("Membres", entry.message)

    def test_weak_password_is_refused(self):
        response = self.client.post(
            reverse("backoffice:create", args=["membres"]),
            {"username": "faible", "email": "faible@example.com", "password": "123", "role": "athlete"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="faible").exists())

    def test_superuser_can_grant_team_access(self):
        boss = User.objects.create_superuser("patron", "patron@example.com", PASSWORD)
        self.client.force_login(boss)
        url = reverse("backoffice:edit", args=["membres", self.member.pk])
        self.assertContains(self.client.get(url), 'name="is_staff"')
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get(url), 'name="is_staff"')

    def test_edit_records_the_changes(self):
        category = Category.objects.create(name="Gants", slug="gants-test", position=5)
        url = reverse("backoffice:edit", args=["categories", category.pk])
        self.client.post(url, {"name": "Gants de boxe MITRUN", "slug": "gants-test", "position": 5})
        category.refresh_from_db()
        self.assertEqual(category.name, "Gants de boxe MITRUN")
        entry = self.last_audit()
        self.assertEqual(entry.action, AuditLog.Action.UPDATE)
        self.assertEqual(entry.metadata["changes"], {"name": ["Gants", "Gants de boxe MITRUN"]})

    def test_edit_without_change_writes_nothing(self):
        category = Category.objects.create(name="Gants", slug="gants-test", position=5)
        before = AuditLog.objects.count()
        self.client.post(reverse("backoffice:edit", args=["categories", category.pk]),
                         {"name": "Gants", "slug": "gants-test", "position": 5})
        self.assertEqual(AuditLog.objects.count(), before)

    def test_member_lookup_by_username(self):
        response = self.client.post(
            reverse("backoffice:create", args=["publications"]),
            {"author": "@sportif", "kind": "news", "text": "Annonce de l'équipe"},
        )
        post = Post.objects.get(text="Annonce de l'équipe")
        self.assertEqual(post.author, self.member)
        self.assertRedirects(response, reverse("backoffice:detail", args=["publications", post.pk]))
        response = self.client.post(
            reverse("backoffice:create", args=["publications"]),
            {"author": "fantome", "kind": "news", "text": "x"},
        )
        self.assertContains(response, "Aucun membre « @fantome »", status_code=400)

    def test_delete_shows_cascade_then_deletes(self):
        post = Post.objects.create(author=self.member, text="À supprimer")
        Comment.objects.create(post=post, author=self.staff, text="Un")
        Comment.objects.create(post=post, author=self.staff, text="Deux")
        url = reverse("backoffice:delete", args=["publications", post.pk])
        response = self.client.get(url)
        self.assertContains(response, "Seront aussi supprimés")
        self.assertIn(("commentaires", 2), response.context["plan"].cascade)
        response = self.client.post(url)
        self.assertRedirects(response, reverse("backoffice:list", args=["publications"]))
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())
        entry = AuditLog.objects.filter(action=AuditLog.Action.DELETE).latest("id")
        self.assertEqual(entry.metadata["removed"], str(post))

    def test_anything_tied_to_a_payment_cannot_be_deleted(self):
        paid(self.member)
        plan = deletion_plan(self.member)
        self.assertFalse(plan.allowed)
        response = self.client.post(reverse("backoffice:delete", args=["membres", self.member.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(pk=self.member.pk).exists())
        self.assertContains(self.client.get(reverse("backoffice:delete", args=["membres", self.member.pk])), "Suppression impossible")

    def test_staff_cannot_delete_own_account(self):
        self.client.post(reverse("backoffice:delete", args=["membres", self.staff.pk]))
        self.assertTrue(User.objects.filter(pk=self.staff.pk).exists())

    def test_upload_is_checked(self):
        fake = SimpleUploadedFile("photo.jpg", b"<?php echo 'pirate'; ?>", content_type="image/jpeg")
        response = self.client.post(
            reverse("backoffice:create", args=["a-la-une"]),
            {"title": "Semi-marathon", "image": fake, "url": "/evenements/", "position": 1, "is_active": "on"},
        )
        self.assertEqual(response.status_code, 400)


@override_settings(MITRUN_PAYMENT_SIMULATION=True, MEDIA_ROOT=MEDIA)
class DecisionTests(BackofficeBase):
    def test_approve_and_reject_pro_requests(self):
        self.client.force_login(self.member)
        self.client.post(reverse("pro:apply"), coach_data())
        application = ProfessionalApplication.objects.get()
        self.client.force_login(self.staff)
        refuse = reverse("backoffice:action", args=["demandes-pro", application.pk, "refuser"])
        self.client.post(refuse, {"message": ""})
        application.refresh_from_db()
        self.assertTrue(application.is_pending)
        approve = reverse("backoffice:action", args=["demandes-pro", application.pk, "approuver"])
        response = self.client.post(approve, {"message": "Bienvenue !"})
        self.assertRedirects(response, reverse("backoffice:detail", args=["demandes-pro", application.pk]),
                             fetch_redirect_response=False)
        self.assertTrue(CoachProfile.objects.filter(user=self.member).exists())
        response = self.client.post(approve, follow=True)
        self.assertContains(response, "plus possible")

    def test_deactivate_and_reactivate_a_member(self):
        url = reverse("backoffice:action", args=["membres", self.member.pk, "desactiver"])
        self.client.post(url, {"message": "Spam répété"})
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)
        self.client.post(reverse("backoffice:action", args=["membres", self.member.pk, "reactiver"]))
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

    def test_cannot_deactivate_yourself(self):
        self.client.post(reverse("backoffice:action", args=["membres", self.staff.pk, "desactiver"]))
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.is_active)

    def test_cancel_event_needs_a_reason(self):
        event = SportEvent.objects.create(
            organizer=self.member, title="Tournoi de quartier", slug="tournoi-test", sport="football", city="Douala",
            venue="Stade", starts_at=timezone.now() + timedelta(days=5), ends_at=timezone.now() + timedelta(days=5, hours=3),
            description="x", capacity=20, price=0, status=SportEvent.Status.PUBLISHED,
        )
        url = reverse("backoffice:action", args=["evenements", event.pk, "annuler"])
        self.client.post(url, {"message": ""})
        event.refresh_from_db()
        self.assertEqual(event.status, SportEvent.Status.PUBLISHED)
        self.client.post(url, {"message": "Terrain inondé"})
        event.refresh_from_db()
        self.assertEqual(event.status, SportEvent.Status.CANCELLED)

    def test_next_url_stays_on_the_site(self):
        message = ContactMessage.objects.create(name="Awa", email="awa@example.com", message="Bonjour")
        url = reverse("backoffice:action", args=["messages-contact", message.pk, "traiter"])
        response = self.client.post(url, {"next": "https://pirate.example.com/"})
        self.assertRedirects(response, reverse("backoffice:detail", args=["messages-contact", message.pk]),
                             fetch_redirect_response=False)
        message.refresh_from_db()
        self.assertTrue(message.is_handled)


class ModerationTests(BackofficeBase):
    def setUp(self):
        super().setUp()
        self.author = User.objects.create_user("auteur", "auteur@example.com", PASSWORD)
        self.post = Post.objects.create(author=self.author, text="Arnaque au maillot")
        file_report(reporter=self.member, target=self.post, reason="scam", details="Il demande un acompte.")
        file_report(reporter=self.staff, target=self.post, reason="spam")

    def test_queue_groups_reports_by_content(self):
        response = self.client.get(reverse("backoffice:moderation"))
        self.assertEqual(len(response.context["queue"]), 1)
        self.assertEqual(response.context["queue"][0]["count"], 2)
        self.assertContains(response, "Il demande un acompte.")
        self.assertEqual(overview.todo_counts()["reports"], 1)

    def test_hiding_handles_every_report_and_can_be_undone(self):
        report = Report.objects.first()
        self.client.post(reverse("backoffice:action", args=["signalements", report.pk, "masquer"]),
                         {"next": reverse("backoffice:moderation")})
        self.post.refresh_from_db()
        self.assertTrue(self.post.is_hidden)
        self.assertFalse(Report.objects.filter(status=Report.Status.OPEN).exists())
        response = self.client.get(reverse("backoffice:moderation"))
        self.assertEqual(response.context["queue"], [])
        self.assertEqual(response.context["hidden"][0]["obj"], self.post)
        self.client.post(reverse("backoffice:action", args=["publications", self.post.pk, "retablir"]))
        self.post.refresh_from_db()
        self.assertFalse(self.post.is_hidden)

    def test_report_notification_points_to_the_back_office(self):
        from apps.notifications.models import Notification

        notification = Notification.objects.filter(recipient=self.staff, kind="report_new").latest("id")
        self.assertEqual(notification.url, reverse("backoffice:moderation"))


@override_settings(MITRUN_PAYMENT_SIMULATION=True)
class DashboardTests(BackofficeBase):
    def test_overview_figures_and_todo(self):
        paid(self.member, amount=12000)
        Post.objects.create(author=self.member, text="Bonjour")
        ContactMessage.objects.create(name="Awa", email="awa@example.com", message="Bonjour")
        response = self.client.get(reverse("backoffice:dashboard"))
        snap = response.context["snap"]
        self.assertEqual(snap["members"]["total"], 1)  # l'équipe n'est pas comptée
        self.assertEqual(snap["members"]["athletes"], 1)
        self.assertEqual(snap["finances"]["revenue"], 12000)
        self.assertEqual(snap["finances"]["mobile_money"], 12000)
        todo = {item["key"]: item["count"] for item in response.context["todo"]}
        self.assertEqual(todo["contact"], 1)
        self.assertContains(response, "À traiter")
        self.assertContains(response, 'data-viz-source="bo-charts"')
        self.assertContains(response, "Live")

    def test_pilotage_series(self):
        paid(self.member, amount=5000)
        response = self.client.get(reverse("backoffice:pilotage"), {"jours": 90})
        data = response.context["data"]
        self.assertEqual(data["days"], 90)
        self.assertEqual(len(data["series"]["days"]), 90)
        self.assertEqual(data["totals"]["volume"], 5000)
        self.assertEqual(data["totals"]["members"], 2)
        self.assertContains(response, 'id="bo-pilot-data"')
        self.assertEqual(self.client.get(reverse("backoffice:pilotage"), {"jours": "abc"}).context["data"]["days"], 30)

    def test_existing_team_pages_use_the_back_office_menu(self):
        for url in (reverse("pro:review_list"), reverse("finance:certifications")):
            response = self.client.get(url)
            self.assertContains(response, 'class="bo-side"')
            self.assertContains(response, 'aria-current="page"')


class SettingsTests(BackofficeBase):
    def test_settings_are_saved_and_audited(self):
        current = PlatformSettings.load()
        data = {
            "commission_rate": "6", "shop_free_sales": 12, "coach_free_visits": 7, "facility_free_visits": 7,
            "booster_price": 3000, "verified_price": 1250, "month_days": 30, "referral_rate": "2",
            "referral_cap": 50000, "about_authors": "Awa\nPaul", "about_story": current.about_story,
        }
        self.client.post(reverse("backoffice:settings"), data)
        saved = PlatformSettings.load()
        self.assertEqual(saved.commission_rate, Decimal("6"))
        self.assertEqual(saved.booster_price, 3000)
        changes = self.last_audit().metadata["changes"]
        self.assertEqual(changes["booster_price"], ["2500", "3000"])
        self.assertIn("commission_rate", changes)

    def test_invalid_settings_are_refused(self):
        response = self.client.post(reverse("backoffice:settings"), {"commission_rate": "80", "month_days": 0})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(PlatformSettings.load().commission_rate, Decimal("5.00"))


@override_settings(MEDIA_ROOT=MEDIA)
class VisualsTests(BackofficeBase):
    def test_replace_and_restore_a_visual(self):
        url = reverse("backoffice:visual_upload", args=["home_visual"])
        response = self.client.post(url, {"file": image_file(), "alt": "Coureuse à Douala"})
        self.assertRedirects(response, f"{reverse('backoffice:visuals')}#visuel-home_visual", fetch_redirect_response=False)
        asset = SiteAsset.objects.get(key="home_visual")
        self.assertEqual(asset.alt, "Coureuse à Douala")
        self.assertEqual(asset_url("home_visual", "img/photos/athlete.jpg"), asset.file.url)
        sent = asset.file.name
        self.client.post(reverse("backoffice:visual_reset", args=["home_visual"]))
        # L'original revient en ligne ; le fichier envoyé reste dans la médiathèque.
        asset.refresh_from_db()
        self.assertFalse(asset.file)
        self.assertTrue(asset.versions.filter(file=sent).exists())
        self.assertTrue(asset.file.storage.exists(sent))
        self.assertTrue(asset_url("home_visual", "img/photos/athlete.jpg").split("?")[0].endswith("img/photos/athlete.jpg"))

    def test_fake_image_is_refused(self):
        fake = SimpleUploadedFile("logo.jpg", b"MZ\x90\x00 pas une image", content_type="image/jpeg")
        response = self.client.post(reverse("backoffice:visual_upload", args=["logo"]), {"file": fake})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(SiteAsset.objects.filter(key="logo").exists())

    def test_unknown_slot_is_404(self):
        response = self.client.post(reverse("backoffice:visual_upload", args=["pirate"]), {"file": image_file()})
        self.assertEqual(response.status_code, 404)
