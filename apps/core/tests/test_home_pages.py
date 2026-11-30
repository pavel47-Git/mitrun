import io
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.core.assets import asset_url
from apps.core.models import ContactMessage, FeaturedItem, SiteAsset, SiteBanner
from apps.events.models import SportEvent
from apps.facilities.models import Facility
from apps.finance.models import PlatformSettings
from apps.notifications.models import Notification
from apps.professional_profiles.models import CoachProfile, FacilityManagerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"
MEDIA = tempfile.mkdtemp(prefix="mitrun-home-")


def image_file(name="visuel.jpg", size=(900, 300)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (184, 255, 79)).save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=MEDIA)
class HomeSectionsTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()

    def test_sections_only_show_when_they_have_content(self):
        response = self.client.get(reverse("core:home"))
        self.assertNotContains(response, "05 / À la une")
        self.assertNotContains(response, "data-carousel3d")
        self.assertNotContains(response, 'data-hcarousel="facilities"')
        self.assertContains(response, "Prêt à passer au niveau supérieur ?")
        self.assertContains(response, "booster-motion")  # animation de secours sans vidéo envoyée

    def test_featured_coaches_events_and_facilities(self):
        FeaturedItem.objects.create(title="Le grand tournoi de l'été", image=image_file(), url="/evenements/")
        FeaturedItem.objects.create(title="Expiré", image=image_file(), url="/", ends_at=timezone.now() - timedelta(days=1))
        for index in range(4):
            coach = User.objects.create_user(f"coach{index}", f"coach{index}@example.com", PASSWORD)
            CoachProfile.objects.create(user=coach, discipline="football", city="Douala")
        manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=manager, structure_name="Arena")
        Facility.objects.create(manager=manager, name="Five Arena", kind="football", description="x", address="x",
                                city="Douala", capacity=10, hourly_price=15000, status="published")
        SportEvent.objects.create(organizer=manager, title="10 km de Douala", sport="running", city="Douala", venue="Stade",
                                  description="x", capacity=50, starts_at=timezone.now() + timedelta(days=3), status="published")
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Le grand tournoi de l&#x27;été")
        self.assertNotContains(response, "Expiré")
        self.assertContains(response, "data-carousel3d")
        self.assertEqual(response.content.decode().count("data-c3d-item"), 4)
        self.assertContains(response, "10 km de Douala")
        self.assertContains(response, 'data-hcarousel="facilities"')

    def test_booster_button_depends_on_the_visitor(self):
        PlatformSettings.load()
        PlatformSettings.objects.update(booster_price=3000)
        self.assertContains(self.client.get(reverse("core:home")), "Créer mon compte pro")
        member = User.objects.create_user("membre", "membre@example.com", PASSWORD)
        self.client.force_login(member)
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Devenir pro pour booster")
        self.assertContains(response, "3 000")
        CoachProfile.objects.create(user=member, discipline="boxe")
        self.assertContains(self.client.get(reverse("core:home")), reverse("finance:booster_buy"))

    def test_site_assets_override_static_images_and_refresh_the_cache(self):
        self.assertTrue(asset_url("home_visual", "img/photos/athlete.jpg").split("?")[0].endswith("athlete.jpg"))
        asset = SiteAsset.objects.create(key="home_visual", file=image_file("accueil.jpg"))
        self.assertEqual(asset_url("home_visual", "img/photos/athlete.jpg"), asset.file.url)
        self.assertContains(self.client.get(reverse("core:home")), asset.file.url)
        asset.delete()
        self.assertTrue(asset_url("home_visual", "img/photos/athlete.jpg").split("?")[0].endswith("athlete.jpg"))

    def test_booster_video_when_uploaded(self):
        video = SimpleUploadedFile("booster.mp4", b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2", content_type="video/mp4")
        SiteAsset.objects.create(key="booster_video", file=video)
        self.assertContains(self.client.get(reverse("core:home")), "data-booster-video")

    def test_page_banner(self):
        SiteBanner.objects.create(page="coachs", image=image_file(), title="Les meilleurs coachs du pays")
        self.assertContains(self.client.get(reverse("profiles:coach_list")), "Les meilleurs coachs du pays")
        self.assertNotContains(self.client.get(reverse("facilities:list")), "page-banner")


class AboutPageTests(TestCase):
    def test_about_page_uses_platform_settings(self):
        PlatformSettings.load()
        PlatformSettings.objects.update(
            about_story="Premier paragraphe.\n\nSecond paragraphe.",
            about_authors="Arsène Goudjo — conception et développement\nPaul Mbarga - coaching",
        )
        response = self.client.get(reverse("core:about"))
        self.assertContains(response, "Premier paragraphe.")
        self.assertContains(response, "Arsène Goudjo")
        self.assertContains(response, "conception et développement")
        self.assertContains(response, "Paul Mbarga")
        self.assertContains(response, "Les bienfaits")
        self.assertContains(response, "5 %")

    def test_about_page_has_default_story(self):
        self.assertContains(self.client.get(reverse("core:about")), "la pratique sportive est riche mais éparpillée")


class ContactTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.data = {"name": "Awa Ndongo", "email": "awa@example.com", "subject": "Partenariat", "message": "Bonjour, nous gérons une salle à Bafoussam."}

    def test_message_is_saved_emailed_and_notified(self):
        response = self.client.post(reverse("core:contact"), {**self.data, "next": "/"})
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        message = ContactMessage.objects.get()
        self.assertEqual(message.email, "awa@example.com")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["mitrun@gmail.com"])
        self.assertIn("Partenariat", mail.outbox[0].subject)
        self.assertTrue(Notification.objects.filter(recipient=self.staff, title__contains="Awa Ndongo").exists())

    def test_ajax_errors_and_honeypot(self):
        response = self.client.post(reverse("core:contact"), {"name": "Awa"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json()["errors"])
        bot = self.client.post(reverse("core:contact"), {**self.data, "company_site": "spam"})
        self.assertFalse(ContactMessage.objects.exists())
        self.assertEqual(bot.status_code, 400)
        ok = self.client.post(reverse("core:contact"), self.data, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertTrue(ok.json()["ok"])

    def test_footer_form_on_every_page_and_contact_page(self):
        self.assertContains(self.client.get(reverse("core:home")), "data-contact-form")
        self.assertContains(self.client.get(reverse("core:terms")), "data-contact-form")
        self.assertContains(self.client.get(reverse("core:contact")), "+237 657 318 872")

    @override_settings(MITRUN_RATE_LIMITS={"contact": (2, 3600)})
    def test_contact_is_rate_limited(self):
        self.client.post(reverse("core:contact"), self.data)
        self.client.post(reverse("core:contact"), self.data)
        self.assertEqual(self.client.post(reverse("core:contact"), self.data).status_code, 429)
