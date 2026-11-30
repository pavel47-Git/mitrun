from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.notifications.models import Notification
from apps.notifications.services import notify, notify_staff, unread_count

User = get_user_model()
PASSWORD = "Sport!Douala2026"


class NotificationTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice", "alice@example.com", PASSWORD)
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)

    def test_only_internal_links_are_kept(self):
        internal = notify(self.alice, Notification.Kind.SYSTEM, "Bonjour", url="/mon-espace/")
        external = notify(self.alice, Notification.Kind.SYSTEM, "Piège", url="https://evil.example/")
        protocol_relative = notify(self.alice, Notification.Kind.SYSTEM, "Piège", url="//evil.example/")
        self.assertEqual(internal.url, "/mon-espace/")
        self.assertEqual(external.url, "")
        self.assertEqual(protocol_relative.url, "")

    def test_notify_staff_reaches_active_staff_only(self):
        User.objects.create_user("chef", "chef@example.com", PASSWORD, is_staff=True)
        User.objects.create_user("ancien", "ancien@example.com", PASSWORD, is_staff=True, is_active=False)
        self.assertEqual(notify_staff(Notification.Kind.SYSTEM, "À traiter"), 1)

    def test_list_requires_login(self):
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 302)

    def test_list_and_counter(self):
        notify(self.alice, Notification.Kind.SYSTEM, "Première")
        notify(self.alice, Notification.Kind.SYSTEM, "Seconde")
        notify(self.bob, Notification.Kind.SYSTEM, "Pour Bob")
        self.client.force_login(self.alice)
        response = self.client.get(reverse("notifications:list"))
        self.assertContains(response, "Première")
        self.assertNotContains(response, "Pour Bob")
        self.assertEqual(self.client.get(reverse("notifications:count")).json(), {"unread": 2})
        home = self.client.get(reverse("core:home"))
        self.assertContains(home, "data-notif-badge>2<")

    def test_opening_marks_read_and_redirects(self):
        notification = notify(self.alice, Notification.Kind.SYSTEM, "Va voir", url="/mon-espace/")
        self.client.force_login(self.alice)
        response = self.client.get(reverse("notifications:open", args=[notification.pk]))
        self.assertRedirects(response, "/mon-espace/")
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)
        self.assertIsNotNone(notification.read_at)

    def test_cannot_open_someone_elses_notification(self):
        notification = notify(self.bob, Notification.Kind.SYSTEM, "Privé")
        self.client.force_login(self.alice)
        response = self.client.get(reverse("notifications:open", args=[notification.pk]))
        self.assertEqual(response.status_code, 404)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)

    def test_mark_all_read(self):
        notify(self.alice, Notification.Kind.SYSTEM, "Un")
        notify(self.alice, Notification.Kind.SYSTEM, "Deux")
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse("notifications:read_all")).status_code, 405)
        self.client.post(reverse("notifications:read_all"))
        self.assertEqual(unread_count(self.alice), 0)

    def test_counter_for_visitor_returns_401(self):
        response = self.client.get(reverse("notifications:count"), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 401)
