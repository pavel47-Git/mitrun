"""
Stories : publication depuis l'éditeur plein écran (JSON), textes et emojis
posés dessus, médias enregistrés dans media/, suppression, vues, expiration 24 h.
"""

import io
import json
import os
from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.posts import services
from apps.posts.forms import OVERLAY_MAX, clean_overlay
from apps.posts.models import STORY_LIFETIME, Story, StoryView

from .test_posts import MEDIA, User, SocialTestCase, image_file, mp4_bytes

EDITOR = {"HTTP_ACCEPT": "application/json", "HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


def big_photo(size=(2400, 3200)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (30, 140, 220)).save(buffer, "JPEG", quality=95)
    return SimpleUploadedFile("IMG_2041.jpg", buffer.getvalue(), content_type="image/jpeg")


def video_file(seconds: float):
    return SimpleUploadedFile("clip.mp4", mp4_bytes(seconds), content_type="video/mp4")


def overlays(*items):
    return json.dumps(list(items))


TITLE = {"type": "text", "text": "Record battu !", "x": 0.5, "y": 0.3, "size": 0.09, "color": "#b8ff4f", "font": "titre", "style": "fond"}
FIRE = {"type": "emoji", "text": "🔥", "x": 0.7, "y": 0.7, "size": 0.2}


@override_settings(MEDIA_ROOT=MEDIA)
class StoryPublishTests(SocialTestCase):
    def publish(self, user=None, **data):
        if user is not None:
            self.client.force_login(user)
        payload = {"kind": "photo", "background": "vert", **data}
        return self.client.post(reverse("posts:story_create"), payload, **EDITOR)

    def test_photo_is_compressed_saved_in_media_and_listed(self):
        response = self.publish(self.alice, media=big_photo(), overlays=overlays(TITLE, FIRE))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        story = Story.objects.get(pk=data["story"]["id"])
        self.assertEqual(story.kind, Story.Kind.PHOTO)
        # Fichier enregistré sous media/stories/AAAA/MM/, réencodé en JPEG de 1080 px de large.
        self.assertTrue(story.media.name.startswith(f"stories/{timezone.now():%Y/%m}/"))
        self.assertTrue(story.media.name.endswith(".jpg"))
        self.assertTrue(os.path.exists(os.path.join(MEDIA, story.media.name)))
        with default_storage.open(story.media.name) as stored, Image.open(stored) as image:
            self.assertEqual(image.width, 1080)
            self.assertEqual(image.format, "JPEG")
        self.assertEqual(data["story"]["url"], story.media.url)
        self.assertTrue(story.media.url.startswith("/media/stories/"))
        # Textes et emojis gardés ; texte lisible déduit pour la modération.
        self.assertEqual([item["text"] for item in story.overlays], ["Record battu !", "🔥"])
        self.assertEqual(story.overlays[0]["font"], "titre")
        self.assertEqual(story.text, "Record battu ! 🔥")
        # Le lecteur reçoit l'adresse du média et les éléments posés.
        feed = self.client.get(reverse("posts:story_feed", args=["alice"])).json()
        self.assertEqual(feed["stories"][0]["url"], story.media.url)
        self.assertEqual(feed["stories"][0]["overlays"], story.overlays)

    def test_video_story_keeps_its_duration(self):
        data = self.publish(self.alice, media=video_file(12)).json()
        story = Story.objects.get(pk=data["story"]["id"])
        self.assertEqual((story.kind, story.duration), (Story.Kind.VIDEO, 12))
        self.assertTrue(story.media.name.endswith(".mp4"))
        self.assertTrue(os.path.exists(os.path.join(MEDIA, story.media.name)))

    def test_text_story_made_of_overlays_only(self):
        data = self.publish(self.alice, kind="text", background="coucher", overlays=overlays(TITLE)).json()
        story = Story.objects.get(pk=data["story"]["id"])
        self.assertEqual((story.kind, story.background, story.text), ("text", "coucher", "Record battu !"))
        self.assertFalse(story.media)

    def test_several_stories_in_a_row(self):
        self.client.force_login(self.alice)
        for _ in range(3):
            self.assertTrue(self.publish(media=image_file()).json()["ok"])
        self.publish(kind="text", text="Et un texte pour finir")
        feed = self.client.get(reverse("posts:story_feed", args=["alice"])).json()
        self.assertEqual([s["kind"] for s in feed["stories"]], ["photo", "photo", "photo", "text"])

    def test_clear_errors_in_json(self):
        self.client.force_login(self.alice)
        cases = [
            ({"media": video_file(45)}, "trop longue"),
            ({"media": SimpleUploadedFile("faux.jpg", b"pas une image", content_type="image/jpeg")}, ""),
            ({}, "Ajoute une photo ou une vidéo"),
            ({"kind": "text"}, "Écris le texte"),
            ({"kind": "text", "overlays": "{pas du json"}, "illisibles"),
            ({"kind": "text", "overlays": overlays(*[FIRE] * (OVERLAY_MAX + 1))}, f"{OVERLAY_MAX} textes ou emojis"),
        ]
        for data, message in cases:
            with self.subTest(message=message or "faux fichier"):
                response = self.publish(**data)
                self.assertEqual(response.status_code, 400)
                payload = response.json()
                self.assertFalse(payload["ok"])
                self.assertIn(message, payload["error"])
        self.assertFalse(Story.objects.exists())

    def test_visitor_is_asked_to_log_in(self):
        response = self.publish(media=image_file())
        self.assertEqual(response.status_code, 401)
        self.assertIn("login_url", response.json())

    def test_classic_form_still_works_without_javascript(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("posts:story_create"), {"kind": "text", "text": "Sans JS", "background": "nuit"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Story.objects.get().text, "Sans JS")
        page = self.client.get(reverse("posts:story_create"))
        self.assertContains(page, "Choisir ou prendre une photo / vidéo")
        self.assertContains(page, 'name="kind" value="text"')

    def test_overlays_are_cleaned(self):
        dirty = {
            "type": "text", "text": "  <b>Allez</b>  ", "x": 7, "y": "nan", "size": 0.0001,
            "color": "url(javascript:alert(1))", "font": "comic", "style": "néon", "onclick": "x",
        }
        self.assertEqual(
            clean_overlay(dirty),
            {"type": "text", "text": "<b>Allez</b>", "x": 1.0, "y": 0.5, "size": 0.03, "color": "#ffffff", "font": "classique", "style": "simple"},
        )
        self.assertIsNone(clean_overlay({"type": "script", "text": "x"}))
        self.assertIsNone(clean_overlay({"type": "text", "text": "   "}))
        self.assertEqual(len(clean_overlay({"type": "text", "text": "a" * 500})["text"]), 120)

    def test_editor_is_on_the_page_for_members_only(self):
        response = self.client.get(reverse("posts:feed"))
        self.assertNotContains(response, "data-story-composer")
        self.client.force_login(self.alice)
        response = self.client.get(reverse("posts:feed"))
        self.assertContains(response, "data-story-composer")
        self.assertContains(response, 'capture="environment"')
        self.assertContains(response, "data-story-compose")


@override_settings(MEDIA_ROOT=MEDIA)
class StoryManageTests(SocialTestCase):
    def photo_story(self, author):
        return services.create_story(author=author, kind=Story.Kind.PHOTO, upload=image_file())

    def test_owner_deletes_story_and_its_file(self):
        story = self.photo_story(self.alice)
        path = os.path.join(MEDIA, story.media.name)
        self.assertTrue(os.path.exists(path))
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(reverse("posts:story_delete", args=[story.pk])).status_code, 403)
        self.client.force_login(self.alice)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertTrue(self.client.post(reverse("posts:story_delete", args=[story.pk])).json()["ok"])
        self.assertFalse(Story.objects.exists())
        self.assertFalse(os.path.exists(path))
        self.assertEqual(self.client.get(reverse("posts:story_feed", args=["alice"])).json()["stories"], [])

    def test_staff_can_delete_any_story(self):
        story = self.photo_story(self.alice)
        staff = User.objects.create_user("equipe", "equipe@example.com", "Sport!Douala2026", is_staff=True)
        self.client.force_login(staff)
        self.assertTrue(self.client.post(reverse("posts:story_delete", args=[story.pk])).json()["ok"])

    def test_owner_sees_own_stories_and_who_viewed_them(self):
        first = self.photo_story(self.alice)
        self.photo_story(self.alice)
        for viewer in (self.bob, self.carla):
            self.client.force_login(viewer)
            self.client.post(reverse("posts:story_view", args=[first.pk]))
        # L'auteur ne compte pas dans ses propres vues.
        self.client.force_login(self.alice)
        self.client.post(reverse("posts:story_view", args=[first.pk]))
        self.assertEqual(StoryView.objects.filter(story=first).count(), 2)
        feed = self.client.get(reverse("posts:story_feed", args=["alice"])).json()
        self.assertTrue(feed["is_owner"])
        self.assertEqual([s["views"] for s in feed["stories"]], [2, 0])
        self.assertTrue(all(s["delete_url"] and s["viewers_url"] for s in feed["stories"]))
        viewers = self.client.get(reverse("posts:story_viewers", args=[first.pk])).json()
        self.assertEqual(viewers["count"], 2)
        self.assertEqual({v["username"] for v in viewers["viewers"]}, {"bob", "carla"})
        # Les autres ne voient ni la liste des vues ni le bouton Supprimer.
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse("posts:story_viewers", args=[first.pk])).status_code, 404)
        other = self.client.get(reverse("posts:story_feed", args=["alice"])).json()
        self.assertFalse(other["is_owner"])
        self.assertEqual(other["stories"][0]["delete_url"], "")

    def test_seen_stories_are_greyed_in_the_rail(self):
        story = self.photo_story(self.bob)
        self.client.force_login(self.alice)
        response = self.client.get(reverse("posts:feed"))
        self.assertNotContains(response, "story-chip is-seen")
        self.client.post(reverse("posts:story_view", args=[story.pk]))
        response = self.client.get(reverse("posts:feed"))
        self.assertContains(response, 'class="story-chip is-seen" type="button" data-story-open="bob"')

    def test_visitor_views_are_kept_in_the_session(self):
        story = self.photo_story(self.bob)
        self.client.post(reverse("posts:story_view", args=[story.pk]))
        self.assertFalse(StoryView.objects.exists())
        rail = self.client.get(reverse("posts:feed")).context["rail"]
        self.assertEqual([(e["author"].username, e["seen"]) for e in rail], [("bob", True)])

    def test_my_story_is_highlighted_with_a_plus(self):
        self.client.force_login(self.alice)
        response = self.client.get(reverse("posts:feed"))
        self.assertContains(response, 'aria-label="Ajouter une story"')
        self.assertContains(response, 'data-story-mine aria-label="Voir ma story" hidden')
        self.photo_story(self.alice)
        response = self.client.get(reverse("posts:feed"))
        self.assertContains(response, 'data-story-mine aria-label="Voir ma story (1)">')
        rail = self.client.get(reverse("posts:feed")).context["rail"]
        self.assertTrue(rail[0]["is_me"])
        self.assertEqual(rail[0]["count"], 1)


@override_settings(MEDIA_ROOT=MEDIA)
class StoryExpiryTests(SocialTestCase):
    def age(self, story, hours):
        created = timezone.now() - timedelta(hours=hours)
        Story.objects.filter(pk=story.pk).update(created_at=created, expires_at=created + STORY_LIFETIME)
        story.refresh_from_db()
        return story

    def test_lifetime_is_24_hours(self):
        story = services.create_story(author=self.alice, kind=Story.Kind.TEXT, text="Go")
        self.assertEqual(STORY_LIFETIME, timedelta(hours=24))
        self.assertAlmostEqual((story.expires_at - timezone.now()).total_seconds(), 24 * 3600, delta=5)

    def test_story_disappears_after_24_hours_but_stays_on_the_wall(self):
        young = self.age(services.create_story(author=self.bob, kind=Story.Kind.TEXT, text="Encore là"), 23.9)
        old = self.age(services.create_story(author=self.bob, kind=Story.Kind.TEXT, text="Expirée"), 24.1)
        self.assertTrue(young.is_active)
        self.assertFalse(old.is_active)
        self.assertEqual(list(services.active_stories()), [young])
        self.client.force_login(self.alice)
        rail = self.client.get(reverse("posts:feed")).context["rail"]
        self.assertEqual([(e["author"].username, e["count"]) for e in rail], [("alice", 0), ("bob", 1)])
        feed = self.client.get(reverse("posts:story_feed", args=["bob"])).json()["stories"]
        self.assertEqual([s["text"] for s in feed], ["Encore là"])
        wall = self.client.get(reverse("posts:story_feed", args=["bob"]), {"mur": "1"}).json()["stories"]
        self.assertEqual([(s["text"], s["expired"]) for s in wall], [("Expirée", True), ("Encore là", False)])

    def test_member_with_only_expired_stories_leaves_the_rail(self):
        self.age(services.create_story(author=self.bob, kind=Story.Kind.TEXT, text="Hier"), 30)
        rail = self.client.get(reverse("posts:feed")).context["rail"]
        self.assertEqual(rail, [])
        self.assertContains(self.client.get(reverse("posts:feed")), "Pas de story en ce moment.")
