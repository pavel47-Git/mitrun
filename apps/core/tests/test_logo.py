from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse

from apps.core.templatetags.mitrun_tags import logo_data_uri

User = get_user_model()


class LogoTests(TestCase):
    def test_logo_files_are_shipped(self):
        for name in ("img/logo-mitrun.png", "img/favicon.png", "img/apple-touch-icon.png"):
            self.assertTrue(finders.find(name), name)

    def test_pages_show_the_real_logo_and_icons(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "img/logo-mitrun.png")
        self.assertContains(response, 'class="logo-mark"')
        self.assertContains(response, "img/favicon.png")
        self.assertContains(response, "img/apple-touch-icon.png")
        self.assertNotContains(response, "logo-mark__m")

    def test_logo_can_be_forced_for_standalone_files(self):
        html = render_to_string("partials/_logo_mark.html", {"logo_src": "data:image/png;base64,AAAA"})
        self.assertIn('src="data:image/png;base64,AAAA"', html)

    def test_data_uri_embeds_the_png(self):
        uri = logo_data_uri()
        self.assertTrue(uri.startswith("data:image/png;base64,"))
        self.assertGreater(len(uri), 1000)
