"""
Gestion des médias étendue à toutes les images du site :
- catalogue des images fixes des gabarits (classées par page et section), chacune remplaçable ;
- images des contenus (couverture d'un événement, bannière de page…) : remplacer, annuler,
  restaurer l'original ou une version, supprimer (retour à l'image par défaut, jamais de trou) ;
- actions réservées à l'équipe ; ombre des bannières présente sur toutes les bannières.
"""

import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.templatetags.static import static
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.backoffice.tests.test_backoffice import PASSWORD, image_file
from apps.core import image_history, media_catalog
from apps.core.assets import asset_url
from apps.core.models import AuditLog, ImageSlot, ImageVersion, SiteAsset, SiteAssetVersion, SiteBanner
from apps.events.models import SportEvent

User = get_user_model()
MEDIA = tempfile.mkdtemp(prefix="mitrun-media-library-")


@override_settings(MEDIA_ROOT=MEDIA)
class LibraryBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.member = User.objects.create_user("orga", "orga@example.com", PASSWORD)
        self.client.force_login(self.staff)


class CatalogTests(LibraryBase):
    def test_every_slot_has_a_page_a_section_and_an_existing_original(self):
        keys = {slot.key for slot in media_catalog.SLOTS}
        self.assertEqual(keys, set(SiteAsset.Key.values))
        pages = {page.key for page in media_catalog.PAGES}
        for slot in media_catalog.SLOTS:
            self.assertIn(slot.page, pages)
            self.assertTrue(slot.section)
            if slot.kind == "image":
                self.assertTrue(finders.find(slot.default), slot.default)

    def test_templates_fall_back_to_the_catalog_original(self):
        self.assertEqual(asset_url("footer_photo"), static("img/photos/pompes.jpg"))
        self.assertEqual(asset_url("shop_hero"), static("img/photos/boutique.jpg"))

    def test_library_is_grouped_by_page_and_section(self):
        response = self.client.get(reverse("backoffice:visuals"))
        pages = response.context["pages"]
        self.assertEqual(pages[0]["key"], "global")
        home = next(page for page in pages if page["key"] == "accueil")
        self.assertIn("Bannière principale", [section["label"] for section in home["sections"]])
        for anchor in ('id="page-accueil"', 'id="page-boutique"', 'id="visuel-footer_photo"', 'id="visuel-home_avatar_1"',
                       "Bannière · Coachs", "Couvertures des événements", "Sections mises en vedette"):
            self.assertContains(response, anchor)

    def test_replacing_a_template_image_reaches_the_public_page_and_can_be_removed(self):
        response = self.client.post(reverse("backoffice:visual_upload", args=["footer_photo"]),
                                    {"file": image_file("pied.jpg"), "alt": "Pompes"})
        self.assertRedirects(response, f"{reverse('backoffice:visuals')}#visuel-footer_photo", fetch_redirect_response=False)
        asset = SiteAsset.objects.get(key="footer_photo")
        self.assertIn(asset.file.url, self.client.get(reverse("core:home")).content.decode())
        # « Supprimer l'image personnalisée » : l'original revient, le fichier reste dans l'historique.
        self.client.post(reverse("backoffice:visual_reset", args=["footer_photo"]))
        asset.refresh_from_db()
        self.assertFalse(asset.file)
        self.assertEqual(asset.versions.count(), 1)
        self.assertIn(static("img/photos/pompes.jpg"), self.client.get(reverse("core:home")).content.decode())

    def test_old_version_can_be_deleted_but_never_the_live_one(self):
        url = reverse("backoffice:visual_upload", args=["home_avatar_2"])
        self.client.post(url, {"file": image_file("a.jpg")})
        self.client.post(url, {"file": image_file("b.jpg")})
        asset = SiteAsset.objects.get(key="home_avatar_2")
        live = asset.versions.get(file=asset.file.name)
        old = asset.versions.exclude(pk=live.pk).get()
        # L'ancienne version est celle qu'« Annuler » remettrait : protégée.
        self.client.post(reverse("backoffice:visual_version_delete", args=["home_avatar_2", old.pk]))
        self.assertTrue(SiteAssetVersion.objects.filter(pk=old.pk).exists())
        self.client.post(reverse("backoffice:visual_upload", args=["home_avatar_2"]), {"file": image_file("c.jpg")})
        old_name = old.file.name
        self.client.post(reverse("backoffice:visual_version_delete", args=["home_avatar_2", old.pk]))
        self.assertFalse(SiteAssetVersion.objects.filter(pk=old.pk).exists())
        self.assertFalse(default_storage.exists(old_name))
        asset.refresh_from_db()
        live = asset.versions.get(file=asset.file.name)
        self.client.post(reverse("backoffice:visual_version_delete", args=["home_avatar_2", live.pk]))
        self.assertTrue(SiteAssetVersion.objects.filter(pk=live.pk).exists())
        self.assertTrue(AuditLog.objects.filter(message__contains="Version supprimée").exists())


class ContentImageTests(LibraryBase):
    def setUp(self):
        super().setUp()
        self.event = SportEvent.objects.create(
            organizer=self.member, title="Tournoi", slug="tournoi", sport="football", city="Douala", venue="Stade",
            starts_at=timezone.now() + timedelta(days=5), description="x", capacity=20, price=0,
            status=SportEvent.Status.PUBLISHED, cover=image_file("cover.jpg"),
        )
        self.original = self.event.cover.name

    def url(self, name, *extra):
        return reverse(f"backoffice:{name}", args=["evenements", self.event.pk, "cover", *extra])

    def test_detail_shows_replace_undo_restore_and_delete(self):
        response = self.client.get(reverse("backoffice:detail", args=["evenements", self.event.pk]))
        self.assertContains(response, 'id="image-cover"')
        self.assertContains(response, self.url("image_replace"))
        self.assertContains(response, "data-bo-replace-cancel")
        self.assertContains(response, self.url("image_clear"))

    def test_replace_then_undo_then_restore_original(self):
        response = self.client.post(self.url("image_replace"), {"img-cover-file": image_file("nouvelle.jpg")})
        self.assertRedirects(response, reverse("backoffice:detail", args=["evenements", self.event.pk]) + "#image-cover",
                             fetch_redirect_response=False)
        self.event.refresh_from_db()
        new_name = self.event.cover.name
        self.assertNotEqual(new_name, self.original)
        self.assertTrue(new_name.endswith(".jpg"))  # optimisée en JPEG
        self.assertTrue(default_storage.exists(self.original))  # l'ancienne n'est jamais supprimée
        slot = ImageSlot.objects.get(field_name="cover", object_id=self.event.pk)
        self.assertEqual(slot.original_name, self.original)
        self.assertEqual(slot.versions.count(), 1)
        # Annuler : l'image précédente revient ; un second « Annuler » refait.
        self.client.post(self.url("image_undo"))
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, self.original)
        self.client.post(self.url("image_undo"))
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, new_name)
        # Restaurer l'original.
        self.client.post(self.url("image_original"))
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, self.original)
        # Remettre une version de l'historique.
        version = ImageVersion.objects.get(slot=slot)
        self.client.post(self.url("image_restore", version.pk))
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, new_name)
        self.assertTrue(AuditLog.objects.filter(message__contains="Image remplacée").exists())

    def test_deleting_the_image_shows_the_default_never_a_hole(self):
        self.client.post(self.url("image_clear"))
        self.event.refresh_from_db()
        self.assertFalse(self.event.cover)
        page = self.client.get(self.event.get_absolute_url()).content.decode()
        self.assertIn(static("img/photos/evenement.jpg"), page)
        self.assertIn("banner-shade", page)
        # Le fichier reste disponible : l'original se restaure.
        self.client.post(self.url("image_original"))
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, self.original)

    def test_required_image_cannot_be_removed(self):
        banner = SiteBanner.objects.create(page="coachs", image=image_file("banniere.jpg"), title="Coachs")
        url = reverse("backoffice:image_clear", args=["bannieres", banner.pk, "image"])
        self.client.post(url)
        banner.refresh_from_db()
        self.assertTrue(banner.image)
        # Mais on peut la remplacer, et la page publique affiche l'ombre adaptative.
        self.client.post(reverse("backoffice:image_replace", args=["bannieres", banner.pk, "image"]),
                         {"img-image-file": image_file("nouvelle.jpg")})
        banner.refresh_from_db()
        self.assertEqual(image_history.slot_for(banner, "image").versions.count(), 1)
        page = self.client.get(reverse("profiles:coach_list")).content.decode()
        self.assertIn(banner.image.url, page)
        self.assertIn('class="page-banner on-media banner-shade" data-banner-shade', page)

    def test_edit_form_change_is_kept_in_history(self):
        data = {
            "title": "Tournoi", "sport": "football", "city": "Douala", "venue": "Stade",
            "starts_at": (timezone.localtime() + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M"), "ends_at": "",
            "description": "x", "capacity": 20, "price": 0, "status": SportEvent.Status.PUBLISHED,
            "cover": image_file("edit.jpg"),
        }
        response = self.client.post(reverse("backoffice:edit", args=["evenements", self.event.pk]), data)
        self.assertEqual(response.status_code, 302)
        slot = image_history.slot_for(self.event, "cover")
        self.assertEqual(slot.original_name, self.original)
        self.assertTrue(slot.can_undo)
        self.client.post(self.url("image_undo"))
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, self.original)

    def test_version_in_use_is_protected_and_others_can_be_deleted(self):
        self.client.post(self.url("image_replace"), {"img-cover-file": image_file("a.jpg")})
        self.client.post(self.url("image_replace"), {"img-cover-file": image_file("b.jpg")})
        self.client.post(self.url("image_replace"), {"img-cover-file": image_file("c.jpg")})
        slot = ImageSlot.objects.get(field_name="cover", object_id=self.event.pk)
        oldest = slot.versions.order_by("created_at", "id").first()
        live = slot.versions.order_by("-created_at", "-id").first()
        self.client.post(self.url("image_version_delete", live.pk))
        self.assertTrue(ImageVersion.objects.filter(pk=live.pk).exists())
        self.client.post(self.url("image_version_delete", oldest.pk))
        self.assertFalse(ImageVersion.objects.filter(pk=oldest.pk).exists())

    def test_deleting_the_element_forgets_its_history(self):
        self.client.post(self.url("image_replace"), {"img-cover-file": image_file("a.jpg")})
        self.assertTrue(ImageSlot.objects.exists())
        image_history.forget(self.event)
        self.assertFalse(ImageSlot.objects.exists())

    def test_actions_are_for_the_team_only(self):
        self.client.force_login(self.member)
        for name in ("image_replace", "image_undo", "image_original", "image_clear"):
            response = self.client.post(self.url(name), {"img-cover-file": image_file("x.jpg")})
            self.assertEqual(response.status_code, 403, name)
        self.assertEqual(self.client.post(reverse("backoffice:visual_upload", args=["logo"]),
                                          {"file": image_file("x.png")}).status_code, 403)
        self.assertEqual(self.client.get(reverse("backoffice:visuals")).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.post(self.url("image_clear")).status_code, 302)
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, self.original)

    def test_unknown_field_or_get_request_is_refused(self):
        self.assertEqual(self.client.post(reverse("backoffice:image_clear", args=["evenements", self.event.pk, "title"])).status_code, 404)
        self.assertEqual(self.client.get(self.url("image_clear")).status_code, 405)

    def test_invalid_file_is_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        fake = SimpleUploadedFile("faux.jpg", b"pas une image", content_type="image/jpeg")
        self.client.post(self.url("image_replace"), {"img-cover-file": fake})
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, self.original)
        self.assertFalse(ImageSlot.objects.exists())
