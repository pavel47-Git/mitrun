from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.core.models import AuditLog
from apps.notifications.models import Notification
from apps.professional_profiles.models import (
    CoachProfile,
    OrganizerProfile,
    ProfessionalApplication,
    SellerProfile,
)
from apps.professional_profiles.services import (
    WELCOME_MESSAGES,
    ApplicationError,
    approve_application,
    available_modes,
    reject_application,
)

User = get_user_model()
PASSWORD = "Sport!Douala2026"
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


def coach_data(**extra):
    data = {
        "activity": "coach",
        "disciplines": ["football"],
        "experience_years": "6",
        "zone": "Bonapriso, Akwa",
        "hourly_rate": "5000",
        "city": "Douala",
        "phone": "657 31 88 72",
        "description": "Ancien joueur de Ligue 2, diplômé d'État, j'entraîne des jeunes depuis six ans.",
        "useful_links": "https://instagram.com/coachpaul\nhttps://youtube.com/@coachpaul",
        "accept_pro_terms": "on",
    }
    data.update(extra)
    return data


def seller_data(**extra):
    data = {
        "activity": "seller",
        "structure_name": "Sport Market Akwa",
        "city": "Douala",
        "description": "Chaussures et maillots neufs et d'occasion.",
        "discipline": "football",
        "experience_years": "4",
        "accept_pro_terms": "on",
    }
    data.update(extra)
    return data


class ApplicationFormTests(TestCase):
    url = reverse("pro:apply")

    def setUp(self):
        self.member = User.objects.create_user("paul", "paul@example.com", PASSWORD)
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.client.force_login(self.member)

    def test_visitor_is_sent_to_login(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={self.url}")
        ajax = self.client.get(self.url, **AJAX)
        self.assertEqual(ajax.status_code, 401)

    def test_modal_fragment_is_a_large_window(self):
        response = self.client.get(self.url, **AJAX)
        self.assertTemplateUsed(response, "professional_profiles/_apply_panel.html")
        self.assertContains(response, 'data-modal-size="xl"')
        self.assertContains(response, "commission de 5 %")

    def test_coach_application(self):
        response = self.client.post(self.url, coach_data())
        self.assertRedirects(response, reverse("accounts:dashboard"))
        application = ProfessionalApplication.objects.get(user=self.member)
        self.assertEqual(application.status, "pending")
        self.assertEqual(application.discipline, "football")
        self.assertEqual(application.hourly_rate, 5000)
        self.assertEqual(application.links, ["https://instagram.com/coachpaul", "https://youtube.com/@coachpaul"])
        self.assertIsNotNone(application.accepted_pro_terms_at)
        self.assertEqual(application.pro_terms_version, "2026-11")
        # L'activité n'existe pas avant la validation (RG03).
        self.assertFalse(CoachProfile.objects.exists())

    def test_staff_is_notified_of_a_new_application(self):
        self.client.post(self.url, coach_data())
        notification = Notification.objects.get(recipient=self.staff)
        self.assertEqual(notification.kind, Notification.Kind.PRO_APPLICATION)
        self.assertEqual(notification.url, reverse("pro:review_list"))
        self.assertFalse(Notification.objects.filter(recipient=self.member).exists())

    def test_coach_requires_a_discipline(self):
        response = self.client.post(self.url, coach_data(disciplines=[]))
        self.assertContains(response, "obligatoire pour cette activité", status_code=400)

    def test_seller_has_no_discipline(self):
        self.client.post(self.url, seller_data())
        application = ProfessionalApplication.objects.get(user=self.member)
        self.assertEqual(application.discipline, "")
        self.assertIsNone(application.experience_years)
        self.assertEqual(application.structure_name, "Sport Market Akwa")

    def test_seller_requires_a_shop_name(self):
        response = self.client.post(self.url, seller_data(structure_name=""))
        self.assertEqual(response.status_code, 400)

    def test_hourly_rate_is_optional_but_at_least_100(self):
        self.client.post(self.url, coach_data(hourly_rate=""))
        self.assertIsNone(ProfessionalApplication.objects.get().hourly_rate)
        ProfessionalApplication.objects.all().delete()
        response = self.client.post(self.url, coach_data(hourly_rate="50"))
        self.assertEqual(response.status_code, 400)

    def test_pro_terms_are_required(self):
        data = coach_data()
        data.pop("accept_pro_terms")
        response = self.client.post(self.url, data)
        self.assertContains(response, "conditions professionnelles", status_code=400)
        self.assertFalse(ProfessionalApplication.objects.exists())

    def test_useful_links_are_checked(self):
        response = self.client.post(self.url, coach_data(useful_links="javascript:alert(1)"))
        self.assertContains(response, "Lien invalide", status_code=400)
        too_many = "\n".join(f"https://site{i}.cm" for i in range(6))
        response = self.client.post(self.url, coach_data(useful_links=too_many))
        self.assertContains(response, "5 liens au maximum", status_code=400)

    def test_only_one_pending_application_per_activity(self):
        self.client.post(self.url, coach_data())
        response = self.client.post(self.url, coach_data())
        self.assertContains(response, "déjà en cours", status_code=400)
        self.assertEqual(ProfessionalApplication.objects.count(), 1)
        # Une autre activité reste possible.
        self.client.post(self.url, seller_data())
        self.assertEqual(ProfessionalApplication.objects.count(), 2)

    def test_cannot_apply_twice_for_a_validated_activity(self):
        self.client.post(self.url, coach_data())
        approve_application(ProfessionalApplication.objects.get(), self.staff)
        response = self.client.post(self.url, coach_data())
        self.assertContains(response, "déjà validée", status_code=400)

    def test_ajax_submission(self):
        response = self.client.post(self.url, coach_data(), **AJAX)
        self.assertEqual(response.json(), {"ok": True, "redirect": reverse("accounts:dashboard")})


class DecisionTests(TestCase):
    def setUp(self):
        self.member = User.objects.create_user("paul", "paul@example.com", PASSWORD)
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.client.force_login(self.member)
        self.client.post(reverse("pro:apply"), coach_data())
        self.application = ProfessionalApplication.objects.get()

    def test_review_page_is_staff_only(self):
        self.assertEqual(self.client.get(reverse("pro:review_list")).status_code, 403)
        self.client.logout()
        response = self.client.get(reverse("pro:review_list"))
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.staff)
        response = self.client.get(reverse("pro:review_list"))
        self.assertContains(response, "@paul")
        self.assertContains(response, "Approuver")

    def test_member_cannot_decide(self):
        url = reverse("pro:review_decision", args=[self.application.pk])
        self.assertEqual(self.client.post(url, {"decision": "approve"}).status_code, 403)
        self.application.refresh_from_db()
        self.assertTrue(self.application.is_pending)

    def test_approval_creates_the_profile_and_welcomes_the_member(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("pro:review_decision", args=[self.application.pk]), {"decision": "approve", "message": ""}
        )
        self.assertRedirects(response, reverse("pro:review_list"))
        profile = CoachProfile.objects.get(user=self.member)
        self.assertEqual(profile.discipline, "football")
        self.assertEqual(profile.experience_years, 6)
        self.assertEqual(profile.application, self.application)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, "approved")
        self.assertEqual(self.application.reviewed_by, self.staff)
        welcome = Notification.objects.get(recipient=self.member, kind=Notification.Kind.PRO_APPROVED)
        self.assertIn(WELCOME_MESSAGES["coach"][:40], welcome.message)
        self.assertTrue(
            AuditLog.objects.filter(action=AuditLog.Action.PRO_DECISION, actor=self.staff).exists()
        )

    def test_refusal_requires_a_reason_and_sends_it(self):
        self.client.force_login(self.staff)
        url = reverse("pro:review_decision", args=[self.application.pk])
        self.client.post(url, {"decision": "reject", "message": ""})
        self.application.refresh_from_db()
        self.assertTrue(self.application.is_pending)
        self.client.post(url, {"decision": "reject", "message": "Merci d'ajouter une copie de ton diplôme."})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, "rejected")
        refusal = Notification.objects.get(recipient=self.member, kind=Notification.Kind.PRO_REJECTED)
        self.assertIn("copie de ton diplôme", refusal.message)
        self.assertFalse(CoachProfile.objects.exists())

    def test_a_decision_is_final(self):
        approve_application(self.application, self.staff)
        with self.assertRaises(ApplicationError):
            approve_application(self.application, self.staff)
        with self.assertRaises(ApplicationError):
            reject_application(self.application, self.staff, "Trop tard")
        self.assertEqual(CoachProfile.objects.count(), 1)

    def test_member_can_reapply_after_a_refusal(self):
        reject_application(self.application, self.staff, "Présentation trop courte.")
        response = self.client.post(reverse("pro:apply"), coach_data())
        self.assertRedirects(response, reverse("accounts:dashboard"))
        self.assertEqual(ProfessionalApplication.objects.filter(status="pending").count(), 1)

    def test_seller_approval_uses_the_shop_name(self):
        self.client.post(reverse("pro:apply"), seller_data())
        approve_application(ProfessionalApplication.objects.get(activity="seller"), self.staff)
        self.assertEqual(SellerProfile.objects.get(user=self.member).business_name, "Sport Market Akwa")


class SwitchModeTests(TestCase):
    def setUp(self):
        self.member = User.objects.create_user("paul", "paul@example.com", PASSWORD)
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.client.force_login(self.member)

    def approve(self, data):
        self.client.post(reverse("pro:apply"), data)
        approve_application(ProfessionalApplication.objects.filter(status="pending").latest("created_at"), self.staff)

    def test_personal_account_only_without_pro_activity(self):
        self.assertEqual([mode["role"] for mode in available_modes(self.member)], ["athlete"])
        response = self.client.post(reverse("pro:switch"), {"role": "coach"})
        self.assertRedirects(response, reverse("accounts:dashboard"))
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, "athlete")

    def test_switch_between_validated_accounts(self):
        self.approve(coach_data())
        self.approve(seller_data())
        modes = [mode["role"] for mode in available_modes(User.objects.get(pk=self.member.pk))]
        self.assertEqual(modes, ["athlete", "coach", "seller"])

        response = self.client.post(reverse("pro:switch"), {"role": "coach", "next": "/membres/paul/"})
        self.assertRedirects(response, "/membres/paul/")
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, "coach")
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.Action.ROLE_SWITCH, actor=self.member).exists())

        home = self.client.get(reverse("core:home"))
        self.assertContains(home, "Changer de compte")
        self.assertContains(home, "account-btn__mode")

    def test_suspended_activity_falls_back_to_personal_account(self):
        self.approve(coach_data())
        self.client.post(reverse("pro:switch"), {"role": "coach"})
        CoachProfile.objects.filter(user=self.member).update(is_active=False)
        self.client.get(reverse("core:home"))
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, "athlete")

    def test_switch_requires_post(self):
        self.assertEqual(self.client.get(reverse("pro:switch")).status_code, 405)

    def test_public_profile_and_dashboard_show_pro_activities(self):
        self.approve(coach_data())
        self.client.post(reverse("pro:apply"), {**seller_data(), "activity": "organizer", "structure_name": "Douala Run"})
        approve_application(ProfessionalApplication.objects.get(activity="organizer"), self.staff)
        self.assertEqual(OrganizerProfile.objects.get(user=self.member).organization_name, "Douala Run")

        profile = self.client.get(reverse("profiles:detail", args=["paul"]))
        self.assertContains(profile, "pro-badges")
        self.assertContains(profile, "Football")
        dashboard = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(dashboard, 'Mes comptes pro<span class="hero__dot">.</span>')
        self.assertContains(dashboard, "Basculer sur ce compte")
