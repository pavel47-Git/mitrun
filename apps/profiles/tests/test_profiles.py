import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.profiles.models import Follow, Profile

User = get_user_model()
PASSWORD = "Sport!Douala2026"
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}
MEDIA = tempfile.mkdtemp(prefix="mitrun-tests-")


def image_upload(name="photo.png", size=(900, 600), fmt="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", size, (184, 255, 79)).save(buffer, format=fmt)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{fmt.lower()}")


@override_settings(MEDIA_ROOT=MEDIA)
class ProfileTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", PASSWORD)
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)

    def test_profile_is_created_with_the_account(self):
        self.assertIsInstance(self.alice.profile, Profile)
        self.assertEqual(self.alice.profile.country, "Cameroun")
        self.assertEqual(self.alice.display_name, "alice")

    def test_public_profile_is_visible_to_visitors(self):
        self.alice.profile.display_name = "Alice Ngo"
        self.alice.profile.bio = "Coureuse de fond à Yaoundé."
        self.alice.profile.save()
        response = self.client.get(reverse("profiles:detail", args=["ALICE"]))
        self.assertContains(response, "Alice Ngo")
        self.assertContains(response, "Coureuse de fond")
        self.assertContains(response, "S'abonner")

    def test_unknown_or_inactive_member_returns_404(self):
        self.assertEqual(self.client.get(reverse("profiles:detail", args=["personne"])).status_code, 404)
        self.bob.is_active = False
        self.bob.save()
        self.assertEqual(self.client.get(reverse("profiles:detail", args=["bob"])).status_code, 404)

    def test_owner_sees_edit_button(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse("profiles:detail", args=["alice"]))
        self.assertContains(response, "Modifier mon profil")
        self.assertNotContains(response, "data-follow>")

    def test_edit_requires_login(self):
        response = self.client.get(reverse("profiles:edit"))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('profiles:edit')}")

    def test_edit_updates_text_fields(self):
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse("profiles:edit"),
            {"display_name": "Alice N.", "bio": "Trail", "city": "Douala", "country": "Cameroun", "website": "https://alice.cm"},
        )
        self.assertRedirects(response, reverse("profiles:detail", args=["alice"]))
        self.alice.profile.refresh_from_db()
        self.assertEqual(self.alice.profile.display_name, "Alice N.")
        self.assertEqual(self.alice.profile.location, "Douala, Cameroun")

    def test_website_must_be_http(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("profiles:edit"), {"website": "javascript:alert(1)", "country": "Cameroun"})
        self.assertEqual(response.status_code, 200)
        self.alice.profile.refresh_from_db()
        self.assertEqual(self.alice.profile.website, "")

    def test_avatar_and_banner_are_normalized(self):
        self.client.force_login(self.alice)
        self.client.post(
            reverse("profiles:edit"),
            {
                "country": "Cameroun",
                "avatar": image_upload("avatar.png", (900, 600)),
                "banner": image_upload("banniere.png", (1000, 1000)),
            },
        )
        profile = Profile.objects.get(user=self.alice)
        with Image.open(profile.avatar.path) as avatar:
            self.assertEqual(avatar.format, "JPEG")
            self.assertEqual(avatar.width, avatar.height)
            self.assertLessEqual(avatar.width, Profile.AVATAR_WIDTH)
        with Image.open(profile.banner.path) as banner:
            self.assertAlmostEqual(banner.width / banner.height, 3.0, delta=0.02)
        self.assertTrue(profile.avatar.name.startswith("avatars/"))

    def test_replacing_avatar_removes_the_old_file(self):
        self.client.force_login(self.alice)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("profiles:edit"), {"country": "Cameroun", "avatar": image_upload()})
        first = Profile.objects.get(user=self.alice).avatar
        first_path = first.path
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("profiles:edit"), {"country": "Cameroun", "avatar": image_upload("autre.png")})
        self.assertFalse(first.storage.exists(first.name))
        self.assertNotEqual(Profile.objects.get(user=self.alice).avatar.path, first_path)

    def test_fake_image_is_refused(self):
        self.client.force_login(self.alice)
        fake = SimpleUploadedFile("photo.jpg", b"<script>alert(1)</script>", content_type="image/jpeg")
        response = self.client.post(reverse("profiles:edit"), {"country": "Cameroun", "avatar": fake})
        self.assertContains(response, "contenu de ce fichier")
        self.assertFalse(Profile.objects.get(user=self.alice).avatar)


class FollowTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", PASSWORD)
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)
        self.url = reverse("profiles:follow", args=["bob"])

    def test_ajax_follow_and_unfollow(self):
        self.client.force_login(self.alice)
        response = self.client.post(self.url, **AJAX)
        self.assertEqual(response.json(), {"ok": True, "following": True, "followers": 1})
        self.assertTrue(Follow.objects.filter(follower=self.alice, following=self.bob).exists())
        response = self.client.post(self.url, **AJAX)
        self.assertEqual(response.json(), {"ok": True, "following": False, "followers": 0})

    def test_cannot_follow_yourself(self):
        self.client.force_login(self.bob)
        response = self.client.post(self.url, **AJAX)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Follow.objects.exists())

    def test_visitor_gets_login_url(self):
        response = self.client.post(self.url, HTTP_REFERER="http://testserver/membres/bob/", **AJAX)
        self.assertEqual(response.status_code, 401)
        self.assertIn("/connexion/?next=", response.json()["login_url"])
        self.assertIn("membres", response.json()["login_url"])

    def test_visitor_without_js_is_redirected_to_login(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith(reverse("accounts:login")))

    def test_follow_requires_post(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_follower_lists(self):
        Follow.objects.create(follower=self.alice, following=self.bob)
        response = self.client.get(reverse("profiles:followers", args=["bob"]))
        self.assertContains(response, "@alice")
        response = self.client.get(reverse("profiles:following", args=["alice"]))
        self.assertContains(response, "@bob")
        profile = self.client.get(reverse("profiles:detail", args=["bob"]))
        stats = {stat["key"]: stat["value"] for stat in profile.context["stats"]}
        self.assertEqual(stats["followers"], 1)

    def test_follow_state_is_shown_on_profile(self):
        Follow.objects.create(follower=self.alice, following=self.bob)
        self.client.force_login(self.alice)
        response = self.client.get(reverse("profiles:detail", args=["bob"]))
        self.assertContains(response, 'aria-pressed="true"')


class TermsPagesTests(TestCase):
    def test_terms_pages(self):
        terms = self.client.get(reverse("core:terms"))
        self.assertContains(terms, "Conditions générales d'utilisation")
        self.assertContains(terms, "Version 2026-11")
        pro = self.client.get(reverse("core:pro_terms"))
        self.assertContains(pro, "5 % du montant brut")
