import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.communities import services
from apps.communities.models import Community, CommunityMembership
from apps.messaging.models import ConversationMember
from apps.notifications.models import Notification

User = get_user_model()
PASSWORD = "Sport!Douala2026"
MEDIA = tempfile.mkdtemp(prefix="mitrun-communities-")


def image_file(name="photo.jpg", size=(600, 600)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (184, 255, 79)).save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def make_community(creator, visibility="public", name="Runners de Bonamoussadi"):
    community = Community(name=name, description="Sorties du dimanche matin.", sport="running", visibility=visibility)
    community.photo.save("photo.jpg", image_file(), save=False)
    return services.create_community(creator=creator, community=community)


@override_settings(MEDIA_ROOT=MEDIA)
class CommunityTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user("owner", "owner@example.com", PASSWORD)
        self.ana = User.objects.create_user("ana", "ana@example.com", PASSWORD)
        self.ben = User.objects.create_user("ben", "ben@example.com", PASSWORD)

    def in_chat(self, community, user):
        return ConversationMember.objects.filter(conversation=community.conversation, user=user).exists()

    def test_create_through_the_form_requires_a_photo(self):
        self.client.force_login(self.owner)
        data = {"name": "Five du jeudi", "sport": "football", "visibility": "public", "description": "Foot à 5 à Bastos."}
        response = self.client.post(reverse("communities:create"), data)
        self.assertContains(response, "La photo de la communauté est obligatoire.")
        response = self.client.post(reverse("communities:create"), {**data, "photo": image_file()})
        community = Community.objects.get()
        self.assertRedirects(response, community.get_absolute_url())
        membership = CommunityMembership.objects.get(community=community)
        self.assertEqual((membership.user, membership.role), (self.owner, "owner"))
        self.assertTrue(self.in_chat(community, self.owner))
        with Image.open(community.photo.path) as photo:
            self.assertEqual(photo.width, photo.height)

    def test_public_join_opens_the_group_chat(self):
        community = make_community(self.owner)
        membership = services.join(community, self.ana)
        self.assertTrue(membership.is_active)
        self.assertTrue(self.in_chat(community, self.ana))
        with self.assertRaises(services.CommunityError):
            services.join(community, self.ana)

    def test_private_join_needs_approval(self):
        community = make_community(self.owner, visibility="private")
        membership = services.join(community, self.ana)
        self.assertEqual(membership.status, "pending")
        self.assertFalse(self.in_chat(community, self.ana))
        self.assertTrue(Notification.objects.filter(recipient=self.owner, kind="community_request").exists())
        with self.assertRaises(services.CommunityError):
            services.approve(community, self.ben, membership)
        services.approve(community, self.owner, membership)
        self.assertTrue(self.in_chat(community, self.ana))
        self.assertTrue(Notification.objects.filter(recipient=self.ana, kind="community_accepted").exists())

    def test_roles_and_removal_rules(self):
        community = make_community(self.owner)
        ana = services.join(community, self.ana)
        ben = services.join(community, self.ben)
        services.set_role(community, self.owner, ana, CommunityMembership.Role.ADMIN)
        services.set_role(community, self.owner, ben, CommunityMembership.Role.ADMIN)
        with self.assertRaises(services.CommunityError):
            services.remove(community, self.ana, ben)
        with self.assertRaises(services.CommunityError):
            services.set_role(community, self.ana, ben, CommunityMembership.Role.MEMBER)
        services.set_role(community, self.owner, ben, CommunityMembership.Role.MEMBER)
        services.remove(community, self.ana, ben)
        self.assertFalse(self.in_chat(community, self.ben))
        owner_membership = CommunityMembership.objects.get(community=community, user=self.owner)
        with self.assertRaises(services.CommunityError):
            services.remove(community, self.ana, owner_membership)

    def test_owner_cannot_leave_and_members_can(self):
        community = make_community(self.owner)
        services.join(community, self.ana)
        with self.assertRaises(services.CommunityError):
            services.leave(community, self.owner)
        services.leave(community, self.ana)
        self.assertFalse(self.in_chat(community, self.ana))

    def test_pages_list_detail_manage_and_chat_access(self):
        community = make_community(self.owner)
        response = self.client.get(reverse("communities:list"), {"sport": "running"})
        self.assertContains(response, "Runners de Bonamoussadi")
        self.assertContains(response, reverse("profiles:members"))
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse("communities:manage", args=[community.slug])).status_code, 404)
        self.assertRedirects(self.client.get(reverse("communities:chat", args=[community.slug])), community.get_absolute_url())
        self.client.post(reverse("communities:join", args=[community.slug]))
        response = self.client.get(reverse("communities:chat", args=[community.slug]))
        self.assertRedirects(response, community.conversation.get_absolute_url())
        self.assertContains(self.client.get(reverse("communities:mine")), "Runners de Bonamoussadi")

    def test_manage_view_accepts_a_request(self):
        community = make_community(self.owner, visibility="private")
        membership = services.join(community, self.ana)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("communities:manage", args=[community.slug])), "Demandes en attente · 1")
        self.client.post(reverse("communities:member_action", args=[community.slug, membership.pk, "accepter"]))
        membership.refresh_from_db()
        self.assertTrue(membership.is_active)

    def test_member_directory(self):
        response = self.client.get(reverse("profiles:members"), {"q": "ana"})
        self.assertContains(response, "@ana")
        self.assertNotContains(response, "@ben")
