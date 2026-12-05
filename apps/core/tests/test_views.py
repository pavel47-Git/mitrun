from decimal import Decimal

from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.core.forms import HONEYPOT_FIELD
from apps.core.navigation import optional_reverse

NNBSP = " "


class HomeTests(TestCase):
    def test_home_renders_hero_and_rubriques(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/home.html")
        self.assertContains(response, "Next-gen sport ecosystem")
        self.assertContains(response, "Accéder à mon espace")
        self.assertContains(response, "Découvrir Mitrun")
        self.assertContains(response, "Espaces sportifs")

    def test_model_section_lives_only_on_the_about_page(self):
        # Les chiffres du modèle (0 XAF, 5 %, démarrage offert) sont présentés dans
        # « Découvrir MITRUN » ; l'accueil ne les répète plus.
        home = self.client.get(reverse("core:home"))
        self.assertNotContains(home, "premières ventes sans commission")
        self.assertNotIn("counters", home.context)
        about = self.client.get(reverse("core:about"))
        self.assertContains(about, 'id="model-title"')

    def test_about_member_counter_counts_active_members(self):
        User = get_user_model()
        User.objects.create_user("a1", "a1@example.com", "MotDePasse!2026")
        User.objects.create_user("a2", "a2@example.com", "MotDePasse!2026", is_active=False)
        response = self.client.get(reverse("core:about"))
        counters = response.context["counters"]
        self.assertEqual(counters[0]["value"], 1)

    def test_all_in_one_section_has_four_photo_cards(self):
        response = self.client.get(reverse("core:home"))
        cards = response.context["all_in_one"]
        self.assertEqual([card["title"] for card in cards], ["Coachs", "Espaces", "Boutique", "Communautés"])
        self.assertContains(response, 'id="tout-en-un"')
        for card in cards:
            self.assertContains(response, card["image"])
        # Tant que les applications n'existent pas, les cartes affichent « Bientôt ».
        if any(card["url"] is None for card in cards):
            self.assertContains(response, "Bientôt")

    def test_photos_are_served_from_static_files(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "img/photos/athlete.jpg")
        self.assertContains(response, 'id="rejoindre"')

    def test_back_button_and_footer_contact_are_present(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "data-back-button")
        self.assertContains(response, "+237 657 318 872")
        self.assertContains(response, "tel:+237657318872")


class ThemeTests(TestCase):
    def test_dark_theme_by_default(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, 'data-theme="dark"')

    def test_light_theme_from_cookie(self):
        self.client.cookies["mitrun_theme"] = "light"
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, 'data-theme="light"')
        self.assertContains(response, 'content="#f4f5f0"')

    def test_unknown_theme_value_is_ignored(self):
        self.client.cookies["mitrun_theme"] = '"><script>'
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, 'data-theme="dark"')


class NavigationTests(TestCase):
    def test_current_page_is_active_and_missing_routes_are_disabled(self):
        response = self.client.get(reverse("core:home"))
        items = {item["label"]: item for item in response.context["nav_items"]}
        self.assertTrue(items["Accueil"]["active"])
        self.assertContains(response, 'aria-current="page"')
        for label in ("Coachs", "Espaces", "Boutique", "Communautés", "Publications"):
            if items[label]["url"] is None:
                self.assertContains(response, f'aria-disabled="true" title="Bientôt disponible">{label}<')

    def test_optional_reverse(self):
        self.assertEqual(optional_reverse("core:home"), "/")
        self.assertIsNone(optional_reverse("inexistant:route"))


class DesignSystemTests(TestCase):
    def test_hidden_outside_development(self):
        self.assertEqual(self.client.get(reverse("core:design_system")).status_code, 404)

    @override_settings(DEBUG=True)
    def test_available_in_development(self):
        response = self.client.get(reverse("core:design_system"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="hp-field"')

    @override_settings(DEBUG=True)
    def test_valid_post_redirects_with_toast(self):
        data = {
            "name": "Arsène",
            "email": "arsene@example.com",
            "sport": "tennis",
            "city": "yaounde",
            "message": "Bonjour",
            "accept": "on",
        }
        response = self.client.post(reverse("core:design_system"), data, follow=True)
        self.assertRedirects(response, reverse("core:design_system"))
        self.assertContains(response, "la démonstration fonctionne")
        self.assertContains(response, "toast--success")

    @override_settings(DEBUG=True)
    def test_bot_post_is_refused(self):
        data = {"name": "Bot", "email": "bot@example.com", "sport": "tennis", "city": "yaounde",
                "message": "spam", "accept": "on", HONEYPOT_FIELD: "spam"}
        response = self.client.post(reverse("core:design_system"), data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Envoi refusé.")


class ErrorPageTests(TestCase):
    def test_custom_404(self):
        response = self.client.get("/cette-page-n-existe-pas/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page introuvable", status_code=404)


class TemplateTagTests(SimpleTestCase):
    def render(self, source, **context):
        return Template("{% load mitrun_tags %}" + source).render(Context(context))

    def test_xaf_formatting_and_rounding(self):
        self.assertEqual(self.render("{{ v|xaf }}", v=12500), f"12{NNBSP}500{NNBSP}XAF")
        self.assertEqual(self.render("{{ v|xaf }}", v=Decimal("1234.5")), f"1{NNBSP}235{NNBSP}XAF")
        self.assertEqual(self.render("{{ v|xaf }}", v=None), "")
        self.assertEqual(self.render("{{ v|amount }}", v="2500000"), f"2{NNBSP}500{NNBSP}000")

    def test_optional_url_tag(self):
        self.assertEqual(self.render('{% optional_url "core:home" %}'), "/")
        self.assertEqual(self.render('{% optional_url "absent:route" %}'), "")
        self.assertEqual(self.render('{% optional_url "absent:route" fallback="#x" %}'), "#x")

    def test_icon_tag(self):
        html = self.render('{% icon "search" 18 %}')
        self.assertIn('<svg class="icon icon--search"', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('width="18"', html)
        labelled = self.render('{% icon "bell" label="Notifications" %}')
        self.assertIn('aria-label="Notifications"', labelled)
        self.assertEqual(self.render('{% icon "inconnue" %}'), "")
