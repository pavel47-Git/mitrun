import os
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

STORY_LIFETIME = timedelta(hours=24)
STORY_REACTIONS = ("🔥", "💪", "😍", "👏", "😂", "🏆")


def _media_path(folder: str, filename: str) -> str:
    extension = os.path.splitext(filename)[1].lower() or ".bin"
    return f"{folder}/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{extension}"


def post_media_upload_to(instance, filename):
    return _media_path("publications", filename)


def story_media_upload_to(instance, filename):
    return _media_path("stories", filename)


class Post(models.Model):
    """
    Publication du fil (cahier des charges 5.4) : texte et médias ; un pro peut
    publier une offre liée à un produit, un espace ou un forfait. Un repartage
    est une publication qui pointe vers l'original (shared_from).
    """

    MAX_MEDIA = 10
    TEXT_MAX = 3000

    class Kind(models.TextChoices):
        NEWS = "news", "Actualité"
        OFFER = "offer", "Offre pro"

    author = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="auteur", on_delete=models.CASCADE, related_name="posts")
    kind = models.CharField("type", max_length=10, choices=Kind.choices, default=Kind.NEWS, db_index=True)
    text = models.TextField("texte", max_length=TEXT_MAX, blank=True)
    shared_from = models.ForeignKey(
        "self", verbose_name="publication repartagée", null=True, blank=True, on_delete=models.SET_NULL, related_name="shares"
    )
    is_share = models.BooleanField("repartage", default=False)
    product = models.ForeignKey(
        "marketplace.Product", verbose_name="produit", null=True, blank=True, on_delete=models.SET_NULL, related_name="posts"
    )
    facility = models.ForeignKey(
        "facilities.Facility", verbose_name="espace", null=True, blank=True, on_delete=models.SET_NULL, related_name="posts"
    )
    offer = models.ForeignKey(
        "offers.Offer", verbose_name="forfait", null=True, blank=True, on_delete=models.SET_NULL, related_name="posts"
    )
    like_count = models.PositiveIntegerField("j'aime", default=0)
    comment_count = models.PositiveIntegerField("commentaires", default=0)
    share_count = models.PositiveIntegerField("partages", default=0)
    is_hidden = models.BooleanField("masquée par la modération", default=False, db_index=True)
    created_at = models.DateTimeField("publiée le", auto_now_add=True, db_index=True)
    edited_at = models.DateTimeField("modifiée le", null=True, blank=True)

    class Meta:
        verbose_name = "publication"
        verbose_name_plural = "publications"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        label = self.text[:60] or ("Repartage" if self.is_share else "Publication")
        return f"{self.author} · {label}"

    def get_absolute_url(self) -> str:
        return reverse("posts:detail", args=[self.pk])

    @property
    def is_offer(self) -> bool:
        return self.kind == self.Kind.OFFER

    @property
    def linked(self):
        """Objet vendu par une offre pro (produit, espace ou forfait)."""
        return self.product or self.facility or self.offer


class PostMedia(models.Model):
    class Kind(models.TextChoices):
        IMAGE = "image", "Photo"
        VIDEO = "video", "Vidéo"

    post = models.ForeignKey(Post, verbose_name="publication", on_delete=models.CASCADE, related_name="media")
    kind = models.CharField("type", max_length=5, choices=Kind.choices)
    file = models.FileField("fichier", upload_to=post_media_upload_to)
    position = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "média"
        verbose_name_plural = "médias"
        ordering = ["position", "pk"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} · publication {self.post_id}"

    @property
    def is_video(self) -> bool:
        return self.kind == self.Kind.VIDEO


class PostLike(models.Model):
    post = models.ForeignKey(Post, verbose_name="publication", on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="post_likes")
    created_at = models.DateTimeField("le", auto_now_add=True)

    class Meta:
        verbose_name = "j'aime"
        verbose_name_plural = "j'aime"
        constraints = [models.UniqueConstraint(fields=["post", "user"], name="one_like_per_post")]
        indexes = [models.Index(fields=["user", "created_at"])]


class Comment(models.Model):
    """
    Commentaire. Une réponse est rattachée au commentaire principal (parent)
    et garde le commentaire visé (reply_to), cf. RG05.
    """

    TEXT_MAX = 1000

    post = models.ForeignKey(Post, verbose_name="publication", on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="auteur", on_delete=models.CASCADE, related_name="comments")
    parent = models.ForeignKey(
        "self", verbose_name="commentaire principal", null=True, blank=True, on_delete=models.CASCADE, related_name="replies"
    )
    reply_to = models.ForeignKey(
        "self", verbose_name="commentaire visé", null=True, blank=True, on_delete=models.SET_NULL, related_name="direct_replies"
    )
    text = models.TextField("texte", max_length=TEXT_MAX)
    like_count = models.PositiveIntegerField("j'aime", default=0)
    is_hidden = models.BooleanField("masqué par la modération", default=False)
    created_at = models.DateTimeField("publié le", auto_now_add=True)

    class Meta:
        verbose_name = "commentaire"
        verbose_name_plural = "commentaires"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["author", "created_at"])]

    def __str__(self) -> str:
        return f"{self.author} · {self.text[:60]}"


class CommentLike(models.Model):
    comment = models.ForeignKey(Comment, verbose_name="commentaire", on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="comment_likes")
    created_at = models.DateTimeField("le", auto_now_add=True)

    class Meta:
        verbose_name = "j'aime de commentaire"
        verbose_name_plural = "j'aime de commentaires"
        constraints = [models.UniqueConstraint(fields=["comment", "user"], name="one_like_per_comment")]


class Story(models.Model):
    """Story : photo, vidéo de 30 s ou texte sur fond coloré, visible 24 h à l'accueil (RG04)."""

    MAX_VIDEO_SECONDS = 30
    TEXT_MAX = 200
    PHOTO_SECONDS = 5

    class Kind(models.TextChoices):
        PHOTO = "photo", "Photo"
        VIDEO = "video", "Vidéo"
        TEXT = "text", "Texte"

    class Background(models.TextChoices):
        GREEN = "vert", "Vert"
        NIGHT = "nuit", "Nuit"
        SUNSET = "coucher", "Coucher de soleil"
        OCEAN = "ocean", "Océan"

    author = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="auteur", on_delete=models.CASCADE, related_name="stories")
    kind = models.CharField("type", max_length=5, choices=Kind.choices)
    media = models.FileField("fichier", upload_to=story_media_upload_to, blank=True)
    text = models.CharField("texte", max_length=TEXT_MAX, blank=True)
    background = models.CharField("fond", max_length=10, choices=Background.choices, default=Background.GREEN)
    duration = models.FloatField("durée (s)", default=PHOTO_SECONDS)
    # Textes et emojis posés sur la story : [{"type": "text", "text": "…", "x": 0.5, "y": 0.4, "size": 0.08, …}].
    # Positions et taille relatives à l'écran 9:16 (0 à 1), contrôlées par StoryForm.clean_overlays.
    overlays = models.JSONField("textes et emojis", default=list, blank=True)
    is_hidden = models.BooleanField("masquée par la modération", default=False)
    created_at = models.DateTimeField("publiée le", auto_now_add=True, db_index=True)
    expires_at = models.DateTimeField("visible jusqu'au", db_index=True)

    class Meta:
        verbose_name = "story"
        verbose_name_plural = "stories"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.author} · {self.get_kind_display()} · {self.created_at:%d/%m %H:%M}"

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = timezone.now() + STORY_LIFETIME
        super().save(*args, **kwargs)

    @property
    def is_active(self) -> bool:
        return self.expires_at > timezone.now()


class StoryView(models.Model):
    story = models.ForeignKey(Story, verbose_name="story", on_delete=models.CASCADE, related_name="views")
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="story_views")
    viewed_at = models.DateTimeField("vue le", auto_now_add=True)

    class Meta:
        verbose_name = "vue de story"
        verbose_name_plural = "vues de stories"
        constraints = [models.UniqueConstraint(fields=["story", "viewer"], name="one_view_per_story")]


class StoryReaction(models.Model):
    story = models.ForeignKey(Story, verbose_name="story", on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="story_reactions")
    emoji = models.CharField("réaction", max_length=8, choices=[(e, e) for e in STORY_REACTIONS])
    created_at = models.DateTimeField("le", auto_now_add=True)

    class Meta:
        verbose_name = "réaction à une story"
        verbose_name_plural = "réactions aux stories"
        constraints = [models.UniqueConstraint(fields=["story", "user"], name="one_reaction_per_story")]
