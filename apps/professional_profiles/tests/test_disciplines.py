"""
Profil coach : de 1 à 5 disciplines différentes (choix multiple, sans doublon), visibles sur la
fiche publique et dans l'annuaire, modifiables par le coach ; libellé « Tarif horaire de base ».
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.professional_profiles.models import CoachProfile, ProfessionalApplication
from apps.professional_profiles.services import approve_application

from .test_pro import PASSWORD, coach_data

User = get_user_model()


class ApplicationDisciplinesTests(TestCase):
    url = reverse("pro:apply")

    def setUp(self):
        self.member = User.objects.create_user("paul", "paul@example.com", PASSWORD)
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.client.force_login(self.member)

    def test_several_disciplines_in_click_order(self):
        self.client.post(self.url, coach_data(disciplines=["football", "fitness", "natation"],
                                              disciplines_order="natation,football,fitness"))
        application = ProfessionalApplication.objects.get()
        self.assertEqual(application.disciplines, ["natation", "football", "fitness"])
        self.assertEqual(application.discipline, "natation")  # la première choisie est la principale
        coach = approve_application(application, self.staff)
        coach = CoachProfile.objects.get(user=self.member)
        self.assertEqual(coach.disciplines, ["natation", "football", "fitness"])
        self.assertEqual(coach.headline, "Natation · Football · Fitness et musculation")

    def test_five_disciplines_at_most(self):
        six = ["football", "fitness", "natation", "tennis", "boxe", "danse"]
        response = self.client.post(self.url, coach_data(disciplines=six))
        self.assertContains(response, "5 disciplines au maximum", status_code=400)
        self.assertFalse(ProfessionalApplication.objects.exists())
        self.client.post(self.url, coach_data(disciplines=six[:5]))
        self.assertEqual(len(ProfessionalApplication.objects.get().disciplines), 5)

    def test_the_same_discipline_counts_once(self):
        self.client.post(self.url, coach_data(disciplines=["boxe", "boxe", "danse"]))
        self.assertEqual(ProfessionalApplication.objects.get().disciplines, ["boxe", "danse"])

    def test_unknown_discipline_is_refused(self):
        response = self.client.post(self.url, coach_data(disciplines=["football", "curling"]))
        self.assertEqual(response.status_code, 400)

    def test_form_shows_the_picker_and_new_rate_label(self):
        response = self.client.get(self.url)
        self.assertContains(response, "data-discipline-picker")
        self.assertContains(response, 'name="disciplines_order"')
        self.assertContains(response, "Tarif horaire de base (XAF)")
        self.assertNotContains(response, ">Tarif horaire (XAF)")


class CoachProfileEditTests(TestCase):
    url = reverse("pro:coach_profile")

    def setUp(self):
        self.coach_user = User.objects.create_user("coach", "coach@example.com", PASSWORD)
        self.coach = CoachProfile.objects.create(user=self.coach_user, discipline="running", city="Douala",
                                                 experience_years=4, hourly_rate=5000)
        self.client.force_login(self.coach_user)

    def post(self, disciplines, **extra):
        data = {"disciplines": disciplines, "experience_years": "4", "zone": "Akwa", "hourly_rate": "5000",
                "city": "Douala", "phone": "", "description": "Coach", "useful_links": ""}
        data.update(extra)
        return self.client.post(self.url, data)

    def test_existing_coach_keeps_its_discipline(self):
        self.assertEqual(self.coach.disciplines, ["running"])
        response = self.client.get(self.url)
        self.assertContains(response, "Mon profil coach")
        self.assertContains(response, "1 / 5")
        self.assertContains(response, "Tarif horaire de base (XAF)")

    def test_coach_adds_disciplines_without_changing_the_main_one(self):
        response = self.post(["football", "running", "yoga"], disciplines_order="football,yoga")
        self.assertRedirects(response, self.url)
        self.coach.refresh_from_db()
        self.assertEqual(self.coach.disciplines, ["running", "football", "yoga"])
        self.assertEqual(self.coach.discipline, "running")

    def test_coach_removes_and_replaces_disciplines(self):
        self.post(["boxe", "danse"], disciplines_order="boxe,danse")
        self.coach.refresh_from_db()
        self.assertEqual(self.coach.disciplines, ["boxe", "danse"])
        self.assertEqual(self.coach.discipline, "boxe")

    def test_at_least_one_and_at_most_five(self):
        self.assertEqual(self.post([]).status_code, 400)
        response = self.post(["football", "fitness", "natation", "tennis", "boxe", "danse"])
        self.assertContains(response, "5 disciplines au maximum", status_code=400)
        self.coach.refresh_from_db()
        self.assertEqual(self.coach.disciplines, ["running"])

    def test_rate_is_only_relabelled(self):
        self.post(["running"], hourly_rate="7500")
        self.coach.refresh_from_db()
        self.assertEqual(self.coach.hourly_rate, 7500)
        self.assertEqual(self.post(["running"], hourly_rate="50").status_code, 400)

    def test_only_coaches_can_open_the_page(self):
        other = User.objects.create_user("membre", "membre@example.com", PASSWORD)
        self.client.force_login(other)
        self.assertRedirects(self.client.get(self.url), reverse("pro:apply"), fetch_redirect_response=False)

    def test_pro_space_links_to_the_page(self):
        response = self.client.get(reverse("pro_space:home"))
        self.assertContains(response, self.url)


class PublicDisciplinesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("coach", "coach@example.com", PASSWORD)
        self.coach = CoachProfile.objects.create(user=self.user, discipline="running", hourly_rate=6000)
        self.coach.disciplines = ["running", "natation", "boxe"]
        self.coach.save()

    def test_profile_lists_every_discipline_and_the_base_rate(self):
        response = self.client.get(reverse("profiles:detail", args=[self.user.username]))
        for label in ("Course à pied", "Natation", "Boxe"):
            self.assertContains(response, label)
        self.assertContains(response, "Tarif horaire de base")
        self.assertNotContains(response, "Tarif indicatif")

    def test_directory_filter_finds_any_discipline(self):
        url = reverse("profiles:coach_list")
        for code in ("running", "natation", "boxe"):
            self.assertIn(self.coach, list(self.client.get(url, {"discipline": code}).context["page"]), code)
        self.assertNotIn(self.coach, list(self.client.get(url, {"discipline": "tennis"}).context["page"]))

    def test_search_finds_a_secondary_discipline(self):
        response = self.client.get(reverse("core:search"), {"q": "natation"})
        self.assertContains(response, self.user.username)

    def test_card_shows_two_disciplines_then_a_count(self):
        self.coach.disciplines = ["running", "natation", "boxe", "danse"]
        self.coach.save()
        self.assertEqual(self.coach.disciplines_short, "Course à pied · Natation +2")


class BackofficeDisciplinesTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        coach_user = User.objects.create_user("coach", "coach@example.com", PASSWORD)
        self.coach = CoachProfile.objects.create(user=coach_user, discipline="tennis", hourly_rate=4000)
        self.client.force_login(self.staff)

    def test_team_edits_disciplines_and_filters_the_list(self):
        url = reverse("backoffice:edit", args=["profils-coachs", self.coach.pk])
        response = self.client.get(url)
        self.assertContains(response, "data-discipline-picker")
        self.assertContains(response, "Tarif horaire de base (XAF)")
        self.client.post(url, {"disciplines": ["tennis", "natation"], "disciplines_order": "tennis,natation",
                               "experience_years": "2", "zone": "", "hourly_rate": "4000", "city": "Douala",
                               "phone": "", "description": "", "useful_links": "", "is_active": "on"})
        self.coach.refresh_from_db()
        self.assertEqual(self.coach.disciplines, ["tennis", "natation"])
        self.assertEqual(self.coach.hourly_rate, 4000)
        listing = self.client.get(reverse("backoffice:list", args=["profils-coachs"]), {"discipline": "natation"})
        self.assertEqual([row["obj"] for row in listing.context["rows"]], [self.coach])
        self.assertContains(listing, "Tarif horaire de base")
