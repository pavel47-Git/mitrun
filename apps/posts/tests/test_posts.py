import io
import shutil
import struct
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.core.media import video_duration
from apps.finance.models import BoostSubscription
from apps.notifications.models import Notification
from apps.payments.services import create_payment
from apps.posts import ranking, services
from apps.posts.forms import StoryForm
from apps.posts.models import Comment, Post, PostLike, Story, StoryReaction, StoryView
from apps.profiles.models import Follow
from apps.reports.models import Report
from apps.reports.services import ReportError, file_report, moderate

User = get_user_model()
PASSWORD = "Sport!Douala2026"
MEDIA = tempfile.mkdtemp(prefix="mitrun-posts-")


def image_file(name="photo.jpg", size=(800, 600)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (184, 255, 79)).save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def mp4_bytes(seconds: float, timescale: int = 1000) -> bytes:
    """Plus petit MP4 lisible par le contrôle de durée : ftyp + moov/mvhd."""
    ftyp_payload = b"isom\x00\x00\x02\x00isomiso2mp41"
    ftyp = struct.pack(">I4s", 8 + len(ftyp_payload), b"ftyp") + ftyp_payload
    mvhd_payload = b"\x00\x00\x00\x00" + struct.pack(">IIII", 0, 0, timescale, int(seconds * timescale)) + b"\x00" * 80
    mvhd = struct.pack(">I4s", 8 + len(mvhd_payload), b"mvhd") + mvhd_payload
    moov = struct.pack(">I4s", 8 + len(mvhd), b"moov") + mvhd
    return ftyp + moov


def webm_bytes(milliseconds: float) -> bytes:
    """En-tête EBML, segment de taille inconnue, Info (TimecodeScale = 1 ms, Duration)."""
    doctype = b"\x42\x82\x84webm"
    header = b"\x1a\x45\xdf\xa3" + bytes([0x80 | len(doctype)]) + doctype
    scale = b"\x2a\xd7\xb1\x83" + (1_000_000).to_bytes(3, "big")
    duration = b"\x44\x89\x88" + struct.pack(">d", milliseconds)
    info_payload = scale + duration
    info = b"\x15\x49\xa9\x66" + bytes([0x80 | len(info_payload)]) + info_payload
    segment = b"\x18\x53\x80\x67\x01\xff\xff\xff\xff\xff\xff\xff" + info
    return header + segment


def make_post(author, text="Séance de fractionné ce matin au stade Omnisports.", **extra):
    return Post.objects.create(author=author, text=text, **extra)


class RankingTests(SimpleTestCase):
    def test_engagement_is_logarithmic_and_weighted(self):
        self.assertAlmostEqual(ranking.engagement(0, 0, 0), 1.0)
        self.assertGreater(ranking.engagement(0, 1, 0), ranking.engagement(2, 0, 0))
        self.assertGreater(ranking.engagement(0, 0, 1), ranking.engagement(0, 1, 0))
        self.assertLess(ranking.engagement(1000, 0, 0), 9)

    def test_freshness_half_life_is_18_hours(self):
        self.assertAlmostEqual(ranking.freshness(18), 0.5)
        self.assertAlmostEqual(ranking.freshness(36), 0.25)

    def test_quality_and_affinity(self):
        self.assertGreater(ranking.quality(True, 120, True), ranking.quality(False, 10, False))
        self.assertGreater(ranking.affinity(True, 3, 2), ranking.affinity(False, 0, 0))

    def test_never_twice_the_same_author_in_a_row(self):
        candidates = [ranking.Candidate(pk=i, author_id=1 if i < 4 else 2, age_hours=i) for i in range(1, 7)]
        ordered = ranking.rank(candidates)
        authors = [c.author_id for c in ordered]
        self.assertTrue(all(a != b for a, b in zip(authors[:4], authors[1:5])))

    def test_at_most_one_sponsored_every_four(self):
        candidates = [
            ranking.Candidate(pk=i, author_id=i, age_hours=1, sponsored=i <= 3, is_offer=i <= 3) for i in range(1, 11)
        ]
        ordered = ranking.rank(candidates)
        positions = [i for i, c in enumerate(ordered) if c.sponsored]
        self.assertGreaterEqual(len(positions), 2)
        self.assertTrue(all(b - a >= 4 for a, b in zip(positions, positions[1:])))

    def test_sponsored_boost_and_followed_author_rank_higher(self):
        plain = ranking.Candidate(pk=1, author_id=1, age_hours=2)
        followed = ranking.Candidate(pk=2, author_id=2, age_hours=2, follows_author=True)
        self.assertGreater(ranking.score(followed), ranking.score(plain))


class VideoDurationTests(SimpleTestCase):
    def test_mp4_and_webm_durations(self):
        self.assertAlmostEqual(video_duration(io.BytesIO(mp4_bytes(12.5)), "mp4"), 12.5)
        self.assertAlmostEqual(video_duration(io.BytesIO(webm_bytes(31_000)), "webm"), 31.0)
        self.assertIsNone(video_duration(io.BytesIO(b"\x1a\x45\xdf\xa3\x80"), "webm"))

    def test_story_video_longer_than_30_seconds_is_refused(self):
        long_video = SimpleUploadedFile("course.mp4", mp4_bytes(42), content_type="video/mp4")
        form = StoryForm({"kind": "photo", "background": "vert"}, {"media": long_video})
        self.assertFalse(form.is_valid())
        self.assertIn("30 secondes", str(form.errors))
        short_video = SimpleUploadedFile("course.mp4", mp4_bytes(15), content_type="video/mp4")
        form = StoryForm({"kind": "photo", "background": "vert"}, {"media": short_video})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual((form.cleaned_data["kind"], form.cleaned_data["duration"]), ("video", 15))


class SocialTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.alice = User.objects.create_user("alice", "alice@example.com", PASSWORD)
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)
        self.carla = User.objects.create_user("carla", "carla@example.com", PASSWORD)


@override_settings(MEDIA_ROOT=MEDIA)
class PostTests(SocialTestCase):
    def test_create_post_with_photos_from_the_composer(self):
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse("posts:create"),
            {"text": "Premier 10 km sous les 45 minutes !", "kind": "news", "media": [image_file("a.jpg"), image_file("b.jpg")]},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertTrue(response.json()["ok"])
        post = Post.objects.get()
        self.assertEqual(post.media.count(), 2)

    def test_empty_post_and_fake_image_are_refused(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("posts:create"), {"text": "  ", "kind": "news"})
        self.assertContains(response, "Écris un texte", status_code=400)
        fake = SimpleUploadedFile("photo.jpg", b"pas une image", content_type="image/jpeg")
        response = self.client.post(reverse("posts:create"), {"text": "x", "kind": "news", "media": [fake]})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Post.objects.exists())

    def test_member_without_pro_activity_cannot_publish_an_offer(self):
        with self.assertRaises(services.PostError):
            services.create_post(author=self.alice, text="Promo", kind=Post.Kind.OFFER, link="product:1")

    def test_like_toggle_updates_the_counter(self):
        post = make_post(self.alice)
        self.client.force_login(self.bob)
        url = reverse("posts:like", args=[post.pk])
        data = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()
        self.assertEqual((data["liked"], data["count"]), (True, 1))
        data = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()
        self.assertEqual((data["liked"], data["count"]), (False, 0))
        self.assertFalse(PostLike.objects.exists())

    def test_reply_is_attached_to_root_and_keeps_target(self):
        post = make_post(self.alice)
        root = services.add_comment(post=post, author=self.bob, text="Bravo !")
        reply = services.add_comment(post=post, author=self.carla, text="@bob d'accord", reply_to=root)
        reply_to_reply = services.add_comment(post=post, author=self.alice, text="@carla merci", reply_to=reply)
        self.assertEqual((reply.parent, reply.reply_to), (root, root))
        self.assertEqual((reply_to_reply.parent, reply_to_reply.reply_to), (root, reply))
        post.refresh_from_db()
        self.assertEqual(post.comment_count, 3)
        self.assertTrue(Notification.objects.filter(recipient=self.alice, kind="post_comment").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.bob, kind="comment_reply").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.carla, kind="comment_reply").exists())

    def test_comment_view_returns_html_and_comment_likes(self):
        post = make_post(self.alice)
        self.client.force_login(self.bob)
        response = self.client.post(
            reverse("posts:comment", args=[post.pk]), {"text": "Belle perf @alice"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )
        data = response.json()
        self.assertIn('class="mention"', data["html"])
        self.assertEqual((data["parent"], data["count"]), (None, 1))
        comment = Comment.objects.get()
        self.client.force_login(self.carla)
        data = self.client.post(reverse("posts:comment_like", args=[comment.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()
        self.assertEqual((data["liked"], data["count"]), (True, 1))

    def test_deleting_a_root_comment_removes_its_replies_from_the_count(self):
        post = make_post(self.alice)
        root = services.add_comment(post=post, author=self.bob, text="Top")
        services.add_comment(post=post, author=self.carla, text="Oui", reply_to=root)
        with self.assertRaises(services.PostError):
            services.delete_comment(root, self.carla)
        self.assertEqual(services.delete_comment(root, self.alice), 0)

    def test_share_counts_on_the_original(self):
        post = make_post(self.alice)
        share = services.share_post(post, self.bob, "À lire !")
        again = services.share_post(share, self.carla)
        post.refresh_from_db()
        self.assertEqual((post.share_count, again.shared_from), (2, post))
        with self.assertRaises(services.PostError):
            services.share_post(post, self.alice)
        services.delete_post(share, self.bob)
        post.refresh_from_db()
        self.assertEqual(post.share_count, 1)

    def test_only_author_or_staff_can_delete_and_hidden_posts_are_404(self):
        post = make_post(self.alice)
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(reverse("posts:delete", args=[post.pk])).status_code, 404)
        Post.objects.filter(pk=post.pk).update(is_hidden=True)
        self.assertEqual(self.client.get(post.get_absolute_url()).status_code, 404)
        self.client.force_login(self.alice)
        self.assertContains(self.client.get(post.get_absolute_url()), "masquée par la modération")

    def test_edit_marks_post_as_modified(self):
        post = make_post(self.alice)
        self.client.force_login(self.alice)
        self.client.post(reverse("posts:edit", args=[post.pk]), {"text": "Texte corrigé", "kind": "news"})
        post.refresh_from_db()
        self.assertEqual(post.text, "Texte corrigé")
        self.assertIsNotNone(post.edited_at)


@override_settings(MEDIA_ROOT=MEDIA)
class FeedTests(SocialTestCase):
    def test_tabs_following_and_offers(self):
        Follow.objects.create(follower=self.alice, following=self.bob)
        make_post(self.bob, text="Post de Bob")
        make_post(self.carla, text="Post de Carla")
        self.client.force_login(self.alice)
        response = self.client.get(reverse("posts:feed"), {"onglet": "abonnements"})
        self.assertContains(response, "Post de Bob")
        self.assertNotContains(response, "Post de Carla")
        response = self.client.get(reverse("posts:feed"), {"onglet": "offres"})
        self.assertNotContains(response, "Post de Bob")

    def test_for_you_prefers_followed_authors(self):
        Follow.objects.create(follower=self.alice, following=self.bob)
        make_post(self.carla, text="Carla")
        make_post(self.bob, text="Bob")
        self.client.force_login(self.alice)
        posts = self.client.get(reverse("posts:feed")).context["posts"]
        self.assertEqual(posts[0].author, self.bob)

    def test_pagination_by_ten_with_infinite_scroll_fragment(self):
        for i in range(12):
            make_post(self.bob if i % 2 else self.carla, text=f"Publication {i}")
        response = self.client.get(reverse("posts:feed"), {"onglet": "recent"})
        self.assertEqual(len(response.context["posts"]), 10)
        self.assertContains(response, "data-infinite")
        fragment = self.client.get(
            reverse("posts:feed"), {"onglet": "recent", "page": 2, "fragment": 1}, HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )
        self.assertEqual(len(fragment.context["posts"]), 2)
        self.assertNotContains(fragment, "<html")

    def test_sponsored_offer_of_a_boosted_pro(self):
        from apps.facilities.models import Facility
        from apps.professional_profiles.models import FacilityManagerProfile

        FacilityManagerProfile.objects.create(user=self.bob, structure_name="Arena")
        facility = Facility.objects.create(
            manager=self.bob, name="Five Arena", kind="football", description="x", address="x", city="Douala",
            capacity=10, hourly_price=15000, status="published",
        )
        now = timezone.now()
        payment = create_payment(payer=self.bob, purpose="booster", amount=2500, description="Booster")
        BoostSubscription.objects.create(user=self.bob, payment=payment, starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=29))
        services.create_post(author=self.bob, text="Créneaux libres ce soir", kind=Post.Kind.OFFER, link=f"facility:{facility.pk}")
        response = self.client.get(reverse("posts:feed"), {"onglet": "offres"})
        self.assertContains(response, "Sponsorisé")
        self.assertContains(response, "Réserver")
        self.assertContains(response, "15\u00a0000")


@override_settings(MEDIA_ROOT=MEDIA)
class StoryTests(SocialTestCase):
    def story(self, author, **extra):
        data = {"kind": Story.Kind.TEXT, "text": "Objectif marathon !"}
        data.update(extra)
        return Story.objects.create(author=author, **data)

    def test_create_text_story_through_the_form(self):
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse("posts:story_create"), {"kind": "text", "text": "Go !", "background": "ocean"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )
        self.assertTrue(response.json()["ok"])
        story = Story.objects.get()
        self.assertEqual((story.kind, story.background), ("text", "ocean"))
        self.assertAlmostEqual((story.expires_at - story.created_at).total_seconds(), 86400, delta=5)

    def test_rail_order_me_followed_then_others_and_seen_go_last(self):
        Follow.objects.create(follower=self.alice, following=self.carla)
        self.story(self.bob)
        carla_story = self.story(self.carla)
        self.client.force_login(self.alice)
        rail = self.client.get(reverse("posts:feed")).context["rail"]
        self.assertEqual([entry["author"].username for entry in rail], ["alice", "carla", "bob"])
        # Une story vue reste dans le bandeau, en gris et en dernier.
        self.client.post(reverse("posts:story_view", args=[carla_story.pk]))
        rail = self.client.get(reverse("posts:feed")).context["rail"]
        self.assertEqual([entry["author"].username for entry in rail], ["alice", "bob", "carla"])
        self.assertEqual([entry.get("seen") for entry in rail[1:]], [False, True])

    def test_views_reactions_and_owner_tools(self):
        story = self.story(self.alice)
        self.client.force_login(self.bob)
        self.client.post(reverse("posts:story_view", args=[story.pk]))
        self.client.post(reverse("posts:story_view", args=[story.pk]))
        self.client.post(reverse("posts:story_react", args=[story.pk]), {"emoji": "🔥"})
        self.client.post(reverse("posts:story_react", args=[story.pk]), {"emoji": "💪"})
        self.assertEqual(StoryView.objects.count(), 1)
        self.assertEqual(StoryReaction.objects.get().emoji, "💪")
        self.assertEqual(Notification.objects.filter(recipient=self.alice, kind="story_reaction").count(), 1)
        self.assertEqual(self.client.get(reverse("posts:story_viewers", args=[story.pk])).status_code, 404)
        self.client.force_login(self.alice)
        self.client.post(reverse("posts:story_view", args=[story.pk]))
        data = self.client.get(reverse("posts:story_viewers", args=[story.pk])).json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["viewers"][0]["reaction"], "💪")
        feed = self.client.get(reverse("posts:story_feed", args=["alice"])).json()
        self.assertTrue(feed["is_owner"])
        self.assertEqual(feed["stories"][0]["views"], 1)

    def test_expired_stories_stay_on_the_wall(self):
        story = self.story(self.alice)
        Story.objects.filter(pk=story.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get(reverse("posts:story_feed", args=["alice"])).json()["stories"], [])
        wall = self.client.get(reverse("posts:story_feed", args=["alice"]), {"mur": "1"}).json()["stories"]
        self.assertEqual(len(wall), 1)
        self.assertTrue(wall[0]["expired"])
        self.assertContains(self.client.get(reverse("profiles:detail", args=["alice"])), "Revoir les stories")

    def test_only_owner_or_staff_deletes(self):
        story = self.story(self.alice)
        self.client.force_login(self.bob)
        self.assertEqual(self.client.post(reverse("posts:story_delete", args=[story.pk])).status_code, 403)
        self.client.force_login(self.alice)
        self.assertTrue(self.client.post(reverse("posts:story_delete", args=[story.pk])).json()["ok"])
        self.assertFalse(Story.objects.exists())

    def test_home_shows_the_story_rail(self):
        self.story(self.bob)
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Stories du moment")
        self.assertContains(response, 'data-story-open="bob"')


@override_settings(MEDIA_ROOT=MEDIA)
class ReportTests(SocialTestCase):
    def test_report_notifies_team_once_and_moderation_hides_content(self):
        staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        post = make_post(self.alice)
        self.client.force_login(self.bob)
        response = self.client.post(
            reverse("reports:create", args=["publication", post.pk]), {"reason": "spam"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )
        self.assertTrue(response.json()["ok"])
        self.assertTrue(Notification.objects.filter(recipient=staff, kind="report_new").exists())
        with self.assertRaises(ReportError):
            file_report(reporter=self.bob, target=post, reason="spam")
        with self.assertRaises(ReportError):
            file_report(reporter=self.alice, target=post, reason="spam")
        file_report(reporter=self.carla, target=post, reason="scam")
        moderate(Report.objects.first(), staff, Report.Status.ACTIONED)
        post.refresh_from_db()
        self.assertTrue(post.is_hidden)
        self.assertFalse(Report.objects.filter(status=Report.Status.OPEN).exists())
        self.assertEqual(Report.objects.get(reporter=self.carla).history.count(), 1)


@override_settings(MEDIA_ROOT=MEDIA)
class ProfileTabsTests(SocialTestCase):
    def test_profile_tabs_and_post_counter(self):
        post = services.create_post(author=self.alice, text="Avec photo", media=[(image_file(), "image")])
        make_post(self.alice, text="Sans photo")
        response = self.client.get(reverse("profiles:detail", args=["alice"]))
        self.assertContains(response, "Avec photo")
        self.assertEqual(response.context["stats"][0]["value"], 2)
        photos = self.client.get(reverse("posts:profile_tab", args=["alice", "photos"]))
        self.assertContains(photos, post.get_absolute_url())
        videos = self.client.get(reverse("posts:profile_tab", args=["alice", "videos"]))
        self.assertContains(videos, "Aucune vidéo")
