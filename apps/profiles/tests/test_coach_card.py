from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.professional_profiles.models import CoachProfile

User = get_user_model()


class CoachCardTests(TestCase):
    def setUp(self):
        cache.clear()
        coach = User.objects.create_user("coachpaul", "paul@example.com", "Sport!Douala2026")
        CoachProfile.objects.create(user=coach, discipline="running", zone="Akwa")

    def test_card_has_banner_notch_avatar_and_full_card_link(self):
        response = self.client.get(reverse("profiles:coach_list"))
        profile_url = reverse("profiles:detail", args=["coachpaul"])
        self.assertContains(response, 'class="coach-card__bg')
        self.assertContains(response, 'class="coach-card__notch"')
        self.assertContains(response, "coach-card__avatar")
        self.assertContains(response, f'<a class="coach-card__hit" href="{profile_url}" tabindex="-1" aria-hidden="true">', html=False)
        self.assertContains(response, f'<a class="coach-card__link" href="{profile_url}">', html=False)
        # Le commentaire du gabarit ne doit jamais s'afficher dans la page.
        self.assertNotContains(response, "CARTE COACH")
