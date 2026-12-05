"""
Médiathèque et mode d'affichage des images (back-office) :
- « Couleur » / « Noir et blanc » enregistré en base et appliqué sur le site public ;
- le fichier original n'est jamais modifié ni supprimé ;
- historique des visuels du site : remplacer, annuler, remettre une version, restaurer l'original.
"""

import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.backoffice.tests.test_backoffice import PASSWORD, image_file
from apps.core.assets import asset_mode, asset_url, mode_for
from apps.core.models import AuditLog, DisplayMode, ImageDisplay, SiteAsset, SiteBanner
from apps.core.templatetags.mitrun_tags import mono

User = get_user_model()
MEDIA = tempfile.mkdtemp(prefix="mitrun-media-")


@override_settings(MEDIA_ROOT=MEDIA)
class MediaBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user("equipe", "equipe@example.com", PASSWORD, is_staff=True)
        self.member = User.objects.create_user("coach_awa", "awa@example.com", PASSWORD)
        self.client.force_login(self.staff)


class DisplayModeTests(MediaBase):
    def setUp(self):
        super().setUp()
        self.profile = self.member.profile
        self.profile.avatar = image_file("awa.jpg")
        self.profile.save()
        self.original_name = self.profile.avatar.name
        with self.profile.avatar.open("rb") as handle:
            self.original_bytes = handle.read()

    def edit(self, **extra):
        data = {"display_name": "Awa", "bio": "", "city": "Douala", "country": "Cameroun", "website": "", **extra}
        return self.client.post(reverse("backoffice:edit", args=["profils", self.profile.pk]), data)

    def test_form_offers_the_display_mode_next_to_each_image(self):
        response = self.client.get(reverse("backoffice:edit", args=["profils", self.profile.pk]))
        self.assertContains(response, "Mode d&#x27;affichage", count=2)  # photo de profil et bannière
        self.assertContains(response, 'name="avatar__display"')
        self.assertContains(response, 'name="banner__display"')
        self.assertContains(response, "Noir et blanc")
        self.assertContains(response, "data-bo-preview")

    def test_black_and_white_is_saved_applied_everywhere_and_keeps_the_file(self):
        response = self.edit(avatar__display="mono", banner__display="color")
        self.assertRedirects(response, reverse("backoffice:detail", args=["profils", self.profile.pk]), fetch_redirect_response=False)
        self.assertEqual(mode_for(self.profile, "avatar"), DisplayMode.MONO)
        # La bannière n'a pas été touchée : aucun choix enregistré pour elle.
        self.assertFalse(ImageDisplay.objects.filter(field_name="banner").exists())
        # Le fichier original est intact (même nom, mêmes octets).
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.avatar.name, self.original_name)
        with self.profile.avatar.open("rb") as handle:
            self.assertEqual(handle.read(), self.original_bytes)
        # Rendu public : la photo porte la classe noir et blanc sur la fiche du membre.
        page = self.client.get(reverse("profiles:detail", args=[self.member.username]))
        self.assertContains(page, f'class="photo-mono" src="{self.profile.avatar.url}"')
        # Journal d'audit : le changement de mode est inscrit.
        entry = AuditLog.objects.filter(action=AuditLog.Action.UPDATE).order_by("-id").first()
        self.assertIn("avatar (mode d'affichage)", entry.metadata["changes"])

    def test_back_to_colour_in_one_click(self):
        self.edit(avatar__display="mono")
        url = reverse("backoffice:image_mode", args=["profils", self.profile.pk, "avatar"])
        detail = self.client.get(reverse("backoffice:detail", args=["profils", self.profile.pk]))
        self.assertContains(detail, "Revenir à la couleur")
        response = self.client.post(url, {"mode": "color"})
        self.assertRedirects(response, reverse("backoffice:detail", args=["profils", self.profile.pk]), fetch_redirect_response=False)
        self.assertEqual(mode_for(self.profile, "avatar"), DisplayMode.COLOR)
        page = self.client.get(reverse("profiles:detail", args=[self.member.username]))
        self.assertNotContains(page, f'class="photo-mono" src="{self.profile.avatar.url}"')
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.avatar.name, self.original_name)

    def test_mode_change_is_reserved_and_checked(self):
        url = reverse("backoffice:image_mode", args=["profils", self.profile.pk, "avatar"])
        self.assertEqual(self.client.post(url, {"mode": "sepia"}).status_code, 302)
        self.assertFalse(ImageDisplay.objects.exists())
        self.assertEqual(
            self.client.post(reverse("backoffice:image_mode", args=["profils", self.profile.pk, "bio"]), {"mode": "mono"}).status_code,
            404,
        )
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(url, {"mode": "mono"}).status_code, 403)
        self.assertFalse(ImageDisplay.objects.exists())

    def test_saving_without_touching_the_mode_records_nothing(self):
        self.assertEqual(self.edit().status_code, 302)
        self.assertEqual(self.edit(avatar__display="color").status_code, 302)
        self.assertFalse(ImageDisplay.objects.exists())

    def test_page_banner_in_black_and_white(self):
        banner = SiteBanner.objects.create(page="coachs", image=image_file("bandeau.jpg"), title="Nos coachs")
        page = self.client.get(reverse("profiles:coach_list"))
        self.assertContains(page, 'class="page-banner__img"')
        self.client.post(reverse("backoffice:image_mode", args=["bannieres", banner.pk, "image"]), {"mode": "mono"})
        page = self.client.get(reverse("profiles:coach_list"))
        self.assertContains(page, 'class="page-banner__img photo-mono"')

    def test_default_rendering_is_kept_until_the_team_chooses(self):
        # Sans choix : couleur, sauf là où MITRUN prévoit du noir et blanc (paramètre du filtre).
        self.assertEqual(mono(self.profile.avatar), "")
        self.assertEqual(mono(self.profile.avatar, "mono"), "photo-mono")
        self.client.post(reverse("backoffice:image_mode", args=["profils", self.profile.pk, "avatar"]), {"mode": "color"})
        self.assertEqual(mono(self.profile.avatar, "mono"), "")
        self.assertEqual(mono(self.profile.banner), "")  # pas d'image : rien

    def test_deleting_an_element_forgets_its_modes(self):
        banner = SiteBanner.objects.create(page="espaces", image=image_file("bandeau.jpg"))
        self.client.post(reverse("backoffice:image_mode", args=["bannieres", banner.pk, "image"]), {"mode": "mono"})
        self.assertEqual(ImageDisplay.objects.count(), 1)
        self.client.post(reverse("backoffice:delete", args=["bannieres", banner.pk]))
        self.assertFalse(SiteBanner.objects.filter(pk=banner.pk).exists())
        self.assertFalse(ImageDisplay.objects.exists())


class MediaLibraryTests(MediaBase):
    def upload(self, key="home_visual", name="visuel.jpg", alt=""):
        return self.client.post(reverse("backoffice:visual_upload", args=[key]), {"file": image_file(name), "alt": alt})

    def asset(self, key="home_visual"):
        return SiteAsset.objects.get(key=key)

    def test_replacing_keeps_every_file_in_the_history(self):
        self.upload(alt="Première")
        first = self.asset().file.name
        self.upload(alt="Seconde")
        asset = self.asset()
        second = asset.file.name
        self.assertNotEqual(first, second)
        self.assertEqual(asset.versions.count(), 2)
        self.assertEqual(asset.current_version.file.name, second)
        storage = asset.file.storage
        self.assertTrue(storage.exists(first), "l'ancien fichier ne doit jamais être supprimé")
        self.assertTrue(storage.exists(second))
        page = self.client.get(reverse("backoffice:visuals"))
        self.assertContains(page, "Original MITRUN")
        self.assertContains(page, "Remettre en ligne")
        self.assertContains(page, "En ligne")

    def test_restore_the_original_then_a_previous_version(self):
        self.upload()
        sent = self.asset().versions.get()
        response = self.client.post(reverse("backoffice:visual_reset", args=["home_visual"]))
        self.assertRedirects(response, f"{reverse('backoffice:visuals')}#visuel-home_visual", fetch_redirect_response=False)
        asset = self.asset()
        self.assertFalse(asset.file)
        self.assertTrue(asset_url("home_visual", "img/photos/athlete.jpg").split("?")[0].endswith("athlete.jpg"))
        self.assertTrue(asset.file.storage.exists(sent.file.name))
        self.client.post(reverse("backoffice:visual_restore", args=["home_visual", sent.pk]))
        asset = self.asset()
        self.assertEqual(asset.file.name, sent.file.name)
        self.assertEqual(asset_url("home_visual", "img/photos/athlete.jpg"), asset.file.url)
        self.assertTrue(AuditLog.objects.filter(message__contains="Version remise en ligne").exists())

    def test_undo_the_last_change_and_redo_it(self):
        self.upload(name="a.jpg")
        first = self.asset().file.name
        self.upload(name="b.jpg")
        second = self.asset().file.name
        self.client.post(reverse("backoffice:visual_undo", args=["home_visual"]))
        self.assertEqual(self.asset().file.name, first)
        self.client.post(reverse("backoffice:visual_undo", args=["home_visual"]))
        self.assertEqual(self.asset().file.name, second)
        # Annuler une restauration de l'original remet la version d'avant.
        self.client.post(reverse("backoffice:visual_reset", args=["home_visual"]))
        self.assertFalse(self.asset().file)
        self.client.post(reverse("backoffice:visual_undo", args=["home_visual"]))
        self.assertEqual(self.asset().file.name, second)

    def test_undo_without_change_does_nothing(self):
        response = self.client.post(reverse("backoffice:visual_undo", args=["logo"]))
        self.assertEqual(response.status_code, 404)  # aucun visuel : rien à annuler
        self.upload(key="logo")
        self.client.post(reverse("backoffice:visual_undo", args=["logo"]))
        self.assertFalse(self.asset("logo").file)  # premier envoi annulé : retour à l'original

    def test_display_mode_of_a_site_visual(self):
        # Le visuel de l'accueil est en noir et blanc par défaut (direction artistique).
        self.assertEqual(asset_mode("home_visual"), DisplayMode.MONO)
        visual = 'photo-mono" src="{}'.format(asset_url("home_visual", "img/photos/athlete.jpg"))
        self.assertContains(self.client.get(reverse("core:home")), visual)
        response = self.client.post(reverse("backoffice:visual_mode", args=["home_visual"]), {"mode": "color"})
        self.assertRedirects(response, f"{reverse('backoffice:visuals')}#visuel-home_visual", fetch_redirect_response=False)
        self.assertEqual(asset_mode("home_visual"), DisplayMode.COLOR)
        self.assertNotContains(self.client.get(reverse("core:home")), visual)
        # Le mode survit au remplacement et à la restauration de l'original.
        self.upload()
        self.client.post(reverse("backoffice:visual_reset", args=["home_visual"]))
        self.assertEqual(asset_mode("home_visual"), DisplayMode.COLOR)
        self.client.post(reverse("backoffice:visual_mode", args=["home_visual"]), {"mode": "mono"})
        self.assertEqual(asset_mode("home_visual"), DisplayMode.MONO)
        self.assertEqual(self.client.post(reverse("backoffice:visual_mode", args=["home_visual"]), {"mode": "x"}).status_code, 302)
        self.assertEqual(asset_mode("home_visual"), DisplayMode.MONO)

    def test_logo_in_black_and_white_keeps_its_file(self):
        self.upload(key="logo")
        name = self.asset("logo").file.name
        self.client.post(reverse("backoffice:visual_mode", args=["logo"]), {"mode": "mono"})
        asset = self.asset("logo")
        self.assertEqual(asset.display_mode, DisplayMode.MONO)
        self.assertEqual(asset.file.name, name)

    def test_media_library_is_reserved_to_the_team(self):
        self.upload()
        version = self.asset().versions.get()
        self.client.force_login(self.member)
        for url in (
            reverse("backoffice:visual_mode", args=["home_visual"]),
            reverse("backoffice:visual_undo", args=["home_visual"]),
            reverse("backoffice:visual_restore", args=["home_visual", version.pk]),
            reverse("backoffice:visual_reset", args=["home_visual"]),
        ):
            self.assertEqual(self.client.post(url, {"mode": "color"}).status_code, 403, url)
        self.assertTrue(self.asset().file)

    def test_a_version_of_another_visual_cannot_be_restored(self):
        self.upload(key="logo")
        logo_version = self.asset("logo").versions.get()
        self.upload(key="home_visual")
        response = self.client.post(reverse("backoffice:visual_restore", args=["home_visual", logo_version.pk]))
        self.assertEqual(response.status_code, 404)

    def test_generic_section_cannot_bypass_the_history(self):
        self.upload()
        asset = self.asset()
        self.assertEqual(self.client.get(reverse("backoffice:edit", args=["visuels", asset.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("backoffice:delete", args=["visuels", asset.pk])).status_code, 404)


class AboutAuthorsTests(MediaBase):
    """Section « Les auteurs » : cartes portrait (noir et blanc par défaut), nom, rôle, présentation."""

    def test_author_cards_replace_the_text_list(self):
        from apps.core.models import AboutAuthor

        page = self.client.get(reverse("core:about"))
        self.assertContains(page, "conception et développement")  # liste en texte tant qu'aucune fiche n'existe
        author = AboutAuthor.objects.create(
            first_name="Arsène", last_name="Goudjo", role="Co-fondateur et directeur technique",
            bio="Conçoit la plateforme et son architecture.", photo=image_file("portrait.jpg"),
        )
        AboutAuthor.objects.create(first_name="Caché", is_active=False)
        page = self.client.get(reverse("core:about"))
        self.assertContains(page, "Arsène <strong>GOUDJO</strong>")
        self.assertContains(page, "Co-fondateur et directeur technique")
        self.assertContains(page, "Conçoit la plateforme")
        self.assertContains(page, f'class="about-author__photo photo-mono" src="{author.photo.url}"')
        self.assertNotContains(page, "conception et développement")
        self.assertNotContains(page, "Caché")

    def test_portrait_mode_follows_the_back_office(self):
        from apps.core.models import AboutAuthor

        author = AboutAuthor.objects.create(first_name="Paul", last_name="Mbarga", photo=image_file("paul.jpg"))
        form = self.client.get(reverse("backoffice:edit", args=["auteurs", author.pk]))
        self.assertContains(form, 'name="photo__display" value="mono"')
        self.assertRegex(form.content.decode(), r'value="mono"[^>]*checked')
        self.client.post(reverse("backoffice:image_mode", args=["auteurs", author.pk, "photo"]), {"mode": "color"})
        page = self.client.get(reverse("core:about"))
        self.assertContains(page, f'class="about-author__photo " src="{author.photo.url}"')

    def test_team_adds_an_author_from_the_back_office(self):
        from apps.core.models import AboutAuthor

        response = self.client.post(reverse("backoffice:create", args=["auteurs"]), {
            "first_name": "Linda", "last_name": "Mbarga", "role": "Coach référente", "bio": "", "position": "1",
            "is_active": "on", "photo": image_file("linda.jpg"),
        })
        author = AboutAuthor.objects.get()
        self.assertRedirects(response, reverse("backoffice:detail", args=["auteurs", author.pk]), fetch_redirect_response=False)
        self.assertTrue(author.photo)
        self.assertContains(self.client.get(reverse("core:about")), "Linda <strong>MBARGA</strong>")


class MenuTests(MediaBase):
    def test_every_section_is_in_a_menu_group(self):
        """Une section rangée dans un groupe absent du menu serait introuvable."""
        from apps.backoffice.registry import GROUPS, all_sections

        groups = {group.key for group in GROUPS}
        self.assertEqual([section.key for section in all_sections() if section.group not in groups], [])

    def test_authors_appear_in_the_menu(self):
        page = self.client.get(reverse("backoffice:dashboard"))
        self.assertContains(page, reverse("backoffice:list", args=["auteurs"]))
        self.assertContains(page, "Auteurs (Découvrir Mitrun)")
