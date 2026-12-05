"""
Bouton flottant « + » de l'en-tête : il regroupe toutes les icônes de la barre
(thème, recherche, notifications, messages, panier) sans en retirer aucune,
et garde les pastilles existantes que le script additionne.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.notifications.models import Notification
from apps.notifications.services import notify

User = get_user_model()
PASSWORD = "Sport!Douala2026"


def dock_html(response) -> str:
    html = response.content.decode()
    start = html.index("data-quick-dock>")
    return html[start:html.index("</header>", start)].split('class="dropdown"')[0]


class QuickDockTests(TestCase):
    def test_visitor_dock_holds_theme_and_search(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, 'data-quick-dock-toggle aria-expanded="false" aria-controls="quick-dock-panel"')
        dock = dock_html(response)
        self.assertIn("data-theme-toggle", dock)
        self.assertIn('aria-label="Rechercher"', dock)
        self.assertNotIn("data-notif-link", dock)

    def test_member_icons_and_badges_are_grouped_in_the_dock(self):
        member = User.objects.create_user("alice", "alice@example.com", PASSWORD)
        notify(member, Notification.Kind.SYSTEM, "Bonjour")
        self.client.force_login(member)
        response = self.client.get(reverse("core:home"))
        dock = dock_html(response)
        for marker in ("data-theme-toggle", 'aria-label="Rechercher"', "data-notif-link", "data-notif-badge>1<",
                       "data-messages-badge", "data-cart-badge", "data-cart-open"):
            self.assertIn(marker, dock)
        # Pastille globale présente (remplie par le script à partir des pastilles ci-dessus).
        self.assertIn("data-quick-dock-badge hidden", dock)
        # Le menu du compte reste hors du bouton flottant, à sa place.
        self.assertContains(response, 'aria-label="Menu du compte"')
        self.assertEqual(response.content.decode().count("data-notif-link"), 1)
