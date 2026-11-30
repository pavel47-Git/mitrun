import io
import shutil
import struct
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.communities import services as communities
from apps.communities.models import Community
from apps.messaging import services
from apps.messaging.models import Conversation, Message
from apps.notifications.models import Notification

User = get_user_model()
PASSWORD = "Sport!Douala2026"
MEDIA = tempfile.mkdtemp(prefix="mitrun-messaging-")
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


def image_file(name="photo.jpg"):
    buffer = io.BytesIO()
    Image.new("RGB", (800, 600), (184, 255, 79)).save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def m4a_bytes(seconds: float) -> bytes:
    ftyp_payload = b"M4A \x00\x00\x02\x00isomiso2"
    ftyp = struct.pack(">I4s", 8 + len(ftyp_payload), b"ftyp") + ftyp_payload
    mvhd_payload = b"\x00\x00\x00\x00" + struct.pack(">IIII", 0, 0, 1000, int(seconds * 1000)) + b"\x00" * 80
    mvhd = struct.pack(">I4s", 8 + len(mvhd_payload), b"mvhd") + mvhd_payload
    return ftyp + struct.pack(">I4s", 8 + len(mvhd), b"moov") + mvhd


WEBM_AUDIO = b"\x1a\x45\xdf\xa3\x87\x42\x82\x84webm" + b"\x00" * 64


class MessagingTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.ana = User.objects.create_user("ana", "ana@example.com", PASSWORD)
        self.ben = User.objects.create_user("ben", "ben@example.com", PASSWORD)
        self.carl = User.objects.create_user("carl", "carl@example.com", PASSWORD)
        self.conversation = services.start_direct(self.ana, self.ben)

    def send(self, user, **data):
        self.client.force_login(user)
        return self.client.post(reverse("messaging:send", args=[self.conversation.pk]), data, **AJAX)


@override_settings(MEDIA_ROOT=MEDIA)
class DirectMessageTests(MessagingTestCase):
    def test_one_private_conversation_per_pair(self):
        self.assertEqual(services.start_direct(self.ben, self.ana), self.conversation)
        with self.assertRaises(services.MessagingError):
            services.start_direct(self.ana, self.ana)
        self.client.force_login(self.carl)
        response = self.client.get(reverse("messaging:start", args=["ana"]))
        self.assertEqual(Conversation.objects.filter(kind="direct").count(), 2)
        self.assertRedirects(response, Conversation.objects.latest("pk").get_absolute_url())

    def test_outsiders_cannot_read_or_write(self):
        self.client.force_login(self.carl)
        self.assertEqual(self.client.get(self.conversation.get_absolute_url()).status_code, 404)
        self.assertEqual(self.send(self.carl, text="Salut").status_code, 404)

    def test_send_text_and_reply_to_a_precise_message(self):
        first = self.send(self.ana, text="On court dimanche ?").json()["message"]
        response = self.send(self.ben, text="Oui, 6 h au stade", reply_to=first["id"]).json()
        reply = Message.objects.get(pk=response["message"]["id"])
        self.assertEqual(reply.reply_to_id, first["id"])
        self.assertIn(f'data-jump="m-{first["id"]}"', response["message"]["html"])

    def test_empty_message_is_refused(self):
        self.assertEqual(self.send(self.ana, text="   ").status_code, 400)

    def test_edit_within_60_seconds_by_author_only(self):
        message = services.send(self.conversation, self.ana, text="Rendez-vous à 6 h")
        self.client.force_login(self.ben)
        url = reverse("messaging:edit", args=[message.pk])
        self.assertEqual(self.client.post(url, {"text": "piraté"}, **AJAX).status_code, 403)
        self.client.force_login(self.ana)
        data = self.client.post(url, {"text": "Rendez-vous à 6 h 30"}, **AJAX).json()
        self.assertIn("modifié", data["html"])
        Message.objects.filter(pk=message.pk).update(created_at=timezone.now() - timedelta(seconds=61))
        self.assertEqual(self.client.post(url, {"text": "trop tard"}, **AJAX).status_code, 403)

    def test_poll_delivers_new_and_edited_messages_and_read_receipts(self):
        cursor = timezone.now().isoformat()
        message = services.send(self.conversation, self.ana, text="Bonjour")
        self.client.force_login(self.ben)
        poll_url = reverse("messaging:poll", args=[self.conversation.pk])
        data = self.client.get(poll_url, {"apres": 0, "depuis": cursor, "vu": 1}, **AJAX).json()
        self.assertEqual([m["id"] for m in data["messages"]], [message.pk])
        services.edit(message, self.ana, "Bonjour à tous")
        data = self.client.get(poll_url, {"apres": message.pk, "depuis": data["cursor"]}, **AJAX).json()
        self.assertEqual([m["id"] for m in data["edited"]], [message.pk])
        self.client.force_login(self.ana)
        data = self.client.get(poll_url, {"apres": message.pk, "depuis": data["cursor"]}, **AJAX).json()
        self.assertTrue(data["read_upto"])
        page = self.client.get(self.conversation.get_absolute_url())
        self.assertContains(page, "msg__ticks is-read")

    def test_unread_badge_and_one_notification_per_wave(self):
        services.send(self.conversation, self.ana, text="Un")
        services.send(self.conversation, self.ana, text="Deux")
        self.assertEqual(services.unread_total(self.ben), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.ben, kind="new_message").count(), 1)
        self.client.force_login(self.ben)
        page = self.client.get(reverse("messaging:inbox"))
        self.assertEqual(page.context["conversations"][0].unread, 2)
        self.client.get(self.conversation.get_absolute_url())
        self.assertEqual(services.unread_total(self.ben), 0)
        services.send(self.conversation, self.ana, text="Trois")
        self.assertEqual(Notification.objects.filter(recipient=self.ben, kind="new_message").count(), 2)

    def test_day_separators(self):
        old = services.send(self.conversation, self.ana, text="Hier soir")
        Message.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=1))
        services.send(self.conversation, self.ana, text="Ce matin")
        self.client.force_login(self.ben)
        page = self.client.get(self.conversation.get_absolute_url())
        self.assertContains(page, "Hier")
        self.assertContains(page, "Aujourd&#x27;hui")

    @override_settings(MITRUN_RATE_LIMITS={"chat": (2, 60)})
    def test_message_rate_limit(self):
        self.send(self.ana, text="1")
        self.send(self.ana, text="2")
        self.assertEqual(self.send(self.ana, text="3").status_code, 429)


@override_settings(MEDIA_ROOT=MEDIA)
class AttachmentTests(MessagingTestCase):
    def test_photo_and_pdf_are_accepted(self):
        data = self.send(self.ana, file=image_file()).json()
        message = Message.objects.get(pk=data["message"]["id"])
        self.assertEqual(message.kind, "image")
        pdf = SimpleUploadedFile("programme.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF", content_type="application/pdf")
        data = self.send(self.ana, file=pdf, text="Le programme").json()
        message = Message.objects.get(pk=data["message"]["id"])
        self.assertEqual((message.kind, message.attachment_name, message.text), ("pdf", "programme.pdf", "Le programme"))

    def test_fake_files_are_refused(self):
        fake = SimpleUploadedFile("photo.jpg", b"MZ\x90\x00 executable", content_type="image/jpeg")
        response = self.send(self.ana, file=fake)
        self.assertEqual(response.status_code, 400)
        exe_as_pdf = SimpleUploadedFile("doc.pdf", b"MZ\x90\x00", content_type="application/pdf")
        self.assertEqual(self.send(self.ana, file=exe_as_pdf).status_code, 400)
        self.assertFalse(Message.objects.exists())

    def test_voice_messages(self):
        voice = SimpleUploadedFile("vocal.webm", WEBM_AUDIO, content_type="audio/webm")
        data = self.send(self.ana, voice=voice, duration=14).json()
        message = Message.objects.get(pk=data["message"]["id"])
        self.assertEqual((message.kind, message.duration), ("voice", 14))
        self.assertIn("data-voice", data["message"]["html"])
        too_long = SimpleUploadedFile("vocal.m4a", m4a_bytes(150), content_type="audio/mp4")
        response = self.send(self.ana, voice=too_long, duration=100)
        self.assertContains(response, "2 minutes", status_code=400)


@override_settings(MEDIA_ROOT=MEDIA)
class GroupChatTests(MessagingTestCase):
    def test_community_chat_is_open_to_active_members_only(self):
        community = Community(name="Five du jeudi", description="Foot", sport="football")
        community.photo.save("photo.jpg", image_file(), save=False)
        community = communities.create_community(creator=self.ana, community=community)
        chat = community.conversation
        communities.join(community, self.ben)
        services.send(chat, self.ben, text="Présent jeudi !")
        self.client.force_login(self.ana)
        page = self.client.get(chat.get_absolute_url())
        self.assertContains(page, "Présent jeudi !")
        self.assertContains(page, "msg__sender")
        communities.leave(community, self.ben)
        with self.assertRaises(services.MessagingError):
            services.send(chat, self.ben, text="Encore là ?")
        self.client.force_login(self.carl)
        self.assertEqual(self.client.get(chat.get_absolute_url()).status_code, 404)

    def test_inbox_lists_private_and_community_conversations(self):
        community = Community(name="Runners", description="Course", sport="running")
        community.photo.save("photo.jpg", image_file(), save=False)
        communities.create_community(creator=self.ana, community=community)
        services.send(self.conversation, self.ben, text="Salut Ana")
        self.client.force_login(self.ana)
        titles = [c.title for c in self.client.get(reverse("messaging:inbox")).context["conversations"]]
        self.assertEqual(set(titles), {"Runners", self.ben.display_name})
        members = self.client.get(reverse("messaging:member_search"), {"q": "car"})
        self.assertContains(members, "@carl")
