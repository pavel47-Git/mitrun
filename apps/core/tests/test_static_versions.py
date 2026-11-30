import json
import re

from django.test import TestCase, override_settings
from django.urls import reverse


class StaticVersionTests(TestCase):
    @override_settings(DEBUG=True)
    def test_modules_are_loaded_with_their_version_in_development(self):
        response = self.client.get(reverse("core:home"))
        html = response.content.decode()
        match = re.search(r'<script type="importmap" nonce="[^"]+">(.*?)</script>', html, re.S)
        self.assertIsNotNone(match, "carte d'import absente")
        imports = json.loads(match.group(1))["imports"]
        cropper = imports.get("/static/js/modules/cropper.js", "")
        self.assertRegex(cropper, r"^/static/js/modules/cropper\.js\?v=\d+$")
        # La carte d'import précède le script principal (sinon elle serait ignorée).
        self.assertLess(html.index('type="importmap"'), html.index("js/app.js"))

    @override_settings(DEBUG=False)
    def test_no_import_map_in_production(self):
        self.assertNotContains(self.client.get(reverse("core:home")), 'type="importmap"')
