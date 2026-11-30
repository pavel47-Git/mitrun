import io
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.facilities.models import Facility
from apps.finance.visits import unique_visits
from apps.professional_profiles.models import FacilityManagerProfile

User = get_user_model()
PASSWORD = "Sport!Douala2026"
MEDIA = tempfile.mkdtemp(prefix="mitrun-facilities-")


def facility_data(**extra):
    data = {
        "name": "Piscine Olympique",
        "kind": "pool",
        "description": "Bassin de 25 m chauffé.",
        "address": "Bastos",
        "city": "Yaoundé",
        "capacity": 40,
        "equipment": "Vestiaires\nDouches",
        "phone": "",
        "hourly_price": 5000,
        "opening_hour": 7,
        "closing_hour": 20,
    }
    data.update(extra)
    return data


@override_settings(MEDIA_ROOT=MEDIA)
class FacilityTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.manager = User.objects.create_user("gerant", "gerant@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=self.manager, structure_name="Aqua SARL")
        self.client.force_login(self.manager)

    def test_only_validated_managers_can_create(self):
        member = User.objects.create_user("membre", "membre@example.com", PASSWORD)
        self.client.force_login(member)
        response = self.client.get(reverse("facilities:create"))
        self.assertRedirects(response, f"{reverse('pro:apply')}?activite=facility_manager", fetch_redirect_response=False)

    def test_create_as_draft_then_publish(self):
        response = self.client.post(reverse("facilities:create"), facility_data())
        self.assertRedirects(response, reverse("facilities:mine"))
        facility = Facility.objects.get()
        self.assertEqual((facility.status, facility.manager), (Facility.Status.DRAFT, self.manager))
        self.assertEqual(facility.equipment_list, ["Vestiaires", "Douches"])
        self.assertNotContains(self.client.get(reverse("facilities:list")), "Piscine Olympique")
        self.client.post(reverse("facilities:toggle", args=[facility.pk]))
        facility.refresh_from_db()
        self.assertTrue(facility.is_published)
        self.assertContains(self.client.get(reverse("facilities:list")), "Piscine Olympique")

    def test_hours_must_be_consistent(self):
        response = self.client.post(reverse("facilities:create"), facility_data(opening_hour=20, closing_hour=8))
        self.assertContains(response, "doit suivre")

    def test_cover_is_cropped_to_16_10(self):
        buffer = io.BytesIO()
        Image.new("RGB", (1000, 1000), (184, 255, 79)).save(buffer, format="PNG")
        upload = SimpleUploadedFile("cover.png", buffer.getvalue(), content_type="image/png")
        self.client.post(reverse("facilities:create"), {**facility_data(), "cover": upload})
        facility = Facility.objects.get()
        with Image.open(facility.cover.path) as cover:
            self.assertAlmostEqual(cover.width / cover.height, 1.6, delta=0.01)

    def test_managers_only_edit_their_own_spaces(self):
        other = User.objects.create_user("autre", "autre@example.com", PASSWORD)
        FacilityManagerProfile.objects.create(user=other, structure_name="Autre")
        facility = Facility.objects.create(manager=other, **facility_data())
        self.assertEqual(self.client.get(reverse("facilities:edit", args=[facility.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("facilities:toggle", args=[facility.pk])).status_code, 404)

    def test_draft_detail_is_private(self):
        facility = Facility.objects.create(manager=self.manager, **facility_data())
        self.assertContains(self.client.get(facility.get_absolute_url()), "Brouillon")
        self.client.logout()
        self.assertEqual(self.client.get(facility.get_absolute_url()).status_code, 404)

    def test_detail_counts_unique_visits_and_shows_default_photo(self):
        facility = Facility.objects.create(manager=self.manager, status="published", **facility_data())
        self.client.get(facility.get_absolute_url())  # le gestionnaire lui-même ne compte pas
        self.client.logout()
        response = self.client.get(facility.get_absolute_url())
        self.client.get(facility.get_absolute_url())
        self.assertContains(response, "img/photos/espace.jpg")
        self.assertContains(response, "Réserver un créneau")
        self.assertEqual(unique_visits("facility", facility.pk), 1)

    def test_list_filters(self):
        Facility.objects.create(manager=self.manager, status="published", **facility_data())
        Facility.objects.create(manager=self.manager, status="published", **facility_data(name="Five Akwa", kind="five", city="Douala"))
        response = self.client.get(reverse("facilities:list"), {"type": "five"})
        self.assertContains(response, "Five Akwa")
        self.assertNotContains(response, "Piscine Olympique")
        response = self.client.get(reverse("facilities:list"), {"ville": "yaoun"})
        self.assertContains(response, "Piscine Olympique")
        self.assertNotContains(response, "Five Akwa")

    def test_availability_endpoint(self):
        facility = Facility.objects.create(manager=self.manager, status="published", **facility_data())
        day = (timezone.localdate() + timedelta(days=2)).isoformat()
        data = self.client.get(reverse("facilities:availability", args=[facility.pk]), {"date": day}).json()
        self.assertEqual(len(data["slots"]), 13)
        self.assertEqual(data["slots"][0], {"hour": 7, "label": "07:00", "status": "free"})
        bad = self.client.get(reverse("facilities:availability", args=[facility.pk]), {"date": "demain"})
        self.assertEqual(bad.status_code, 400)
