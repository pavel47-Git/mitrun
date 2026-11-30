from django.test import TestCase
from django.urls import reverse


class HeroTitleTests(TestCase):
    def test_official_title_replaces_the_old_slogan(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, '<span class="hero__line">Creative</span>', html=False)
        self.assertContains(response, '<span class="hero__line">Sport</span>', html=False)
        # « ECOSYSTEM » en contour large, point final vert lime plein.
        self.assertContains(response, '<span class="hero__line hero__line--outline">Ecosystem<span class="hero__dot">.</span></span>', html=False)
        for old in ("Bouge.", "Réserve.", "Progresse."):
            self.assertNotContains(response, old)
