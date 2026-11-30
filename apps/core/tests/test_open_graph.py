from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.events.models import SportEvent

User = get_user_model()


class OpenGraphTests(TestCase):
    def test_default_preview_on_every_page(self):
        self.assertTrue(finders.find("img/og-default.jpg"))
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, '<meta property="og:title" content="MITRUN · Creative sport ecosystem">', html=False)
        self.assertContains(response, '<meta property="og:image" content="http://testserver/static/img/og-default.jpg', html=False)
        self.assertContains(response, '<meta property="og:url" content="http://testserver/">', html=False)
        self.assertContains(response, 'name="twitter:card" content="summary_large_image"', html=False)

    def test_detail_page_uses_its_own_title_and_text(self):
        organizer = User.objects.create_user("club", "club@example.com", "Sport!Douala2026")
        event = SportEvent.objects.create(
            organizer=organizer, title="Semi-marathon de Douala", slug="semi-douala", sport="running", city="Douala",
            venue="Stade", starts_at=timezone.now() + timedelta(days=5), ends_at=timezone.now() + timedelta(days=5, hours=3),
            description="21,1 km\nà travers <b>Bonanjo</b> et Akwa.", capacity=100, price=5000, status=SportEvent.Status.PUBLISHED,
        )
        response = self.client.get(event.get_absolute_url())
        self.assertContains(response, '<meta property="og:title" content="Semi-marathon de Douala">', html=False)
        # Texte nettoyé : ni balises ni retours à la ligne dans l'aperçu.
        self.assertContains(response, 'content="21,1 km à travers Bonanjo et Akwa."', html=False)
        # Sans photo de couverture, le visuel MITRUN prend le relais.
        self.assertContains(response, "/static/img/og-default.jpg", html=False)
        self.assertContains(response, f'<meta property="og:url" content="http://testserver{event.get_absolute_url()}">', html=False)
