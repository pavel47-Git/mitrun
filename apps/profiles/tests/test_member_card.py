from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PASSWORD = "Sport!Douala2026"


class MemberCardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.awa = User.objects.create_user("awa", "awa@example.com", PASSWORD)
        self.awa.profile.city = "Yaoundé"
        self.awa.profile.bio = "Fitness et course à pied."
        self.awa.profile.save()
        self.viewer = User.objects.create_user("arsene", "arsene@example.com", PASSWORD)

    def test_members_page_uses_the_portrait_card(self):
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("profiles:members"))
        profile_url = reverse("profiles:detail", args=["awa"])
        self.assertContains(response, 'class="member-tiles"')
        self.assertContains(response, 'class="profile-card on-media"')
        self.assertContains(response, 'class="profile-card__blur"')
        self.assertContains(response, f'<a class="profile-card__hit" href="{profile_url}" tabindex="-1" aria-hidden="true">', html=False)
        self.assertContains(response, "Fitness et course à pied.")
        self.assertContains(response, reverse("profiles:follow", args=["awa"]))
        self.assertContains(response, reverse("messaging:start", args=["awa"]))
        # Le commentaire du gabarit ne doit jamais apparaître dans la page.
        self.assertNotContains(response, "CARTE MEMBRE")

    def test_own_card_offers_profile_edit_instead_of_follow(self):
        self.client.force_login(self.awa)
        response = self.client.get(reverse("profiles:members"), {"q": "awa"})
        self.assertContains(response, reverse("profiles:edit"))
        self.assertNotContains(response, reverse("profiles:follow", args=["awa"]))
