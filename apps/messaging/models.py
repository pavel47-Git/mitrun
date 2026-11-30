import os
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

EDIT_WINDOW = timedelta(seconds=60)
VOICE_MAX_SECONDS = 120


def attachment_upload_to(instance, filename):
    extension = os.path.splitext(filename)[1].lower() or ".bin"
    return f"messages/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{extension}"


class Conversation(models.Model):
    """
    Discussion (cahier des charges 8.2) : privée entre deux membres, ou chat de
    groupe d'une communauté. Les messages d'une communauté sont rattachés à sa
    discussion de groupe (un seul modèle de message pour les deux usages).
    """

    class Kind(models.TextChoices):
        DIRECT = "direct", "Privée"
        COMMUNITY = "community", "Communauté"

    kind = models.CharField("type", max_length=10, choices=Kind.choices, default=Kind.DIRECT)
    community = models.OneToOneField(
        "communities.Community", verbose_name="communauté", null=True, blank=True, on_delete=models.CASCADE, related_name="conversation"
    )
    direct_key = models.CharField("clé de la paire", max_length=40, unique=True, null=True, blank=True)
    last_message_at = models.DateTimeField("dernier message", null=True, blank=True, db_index=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True)

    class Meta:
        verbose_name = "discussion"
        verbose_name_plural = "discussions"
        ordering = ["-last_message_at", "-created_at"]

    def __str__(self) -> str:
        if self.kind == self.Kind.COMMUNITY and self.community_id:
            return f"Chat · {self.community}"
        return f"Discussion privée n° {self.pk}"

    def get_absolute_url(self) -> str:
        return reverse("messaging:conversation", args=[self.pk])

    @property
    def is_direct(self) -> bool:
        return self.kind == self.Kind.DIRECT

    @staticmethod
    def key_for(first, second) -> str:
        low, high = sorted((first.pk, second.pk))
        return f"{low}-{high}"


class ConversationMember(models.Model):
    """Participant d'une discussion ; last_read_at sert aux non-lus et aux accusés de lecture ✓✓."""

    conversation = models.ForeignKey(Conversation, verbose_name="discussion", on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="membre", on_delete=models.CASCADE, related_name="conversation_memberships")
    last_read_at = models.DateTimeField("lu jusqu'au", null=True, blank=True)
    joined_at = models.DateTimeField("depuis le", auto_now_add=True)

    class Meta:
        verbose_name = "participant"
        verbose_name_plural = "participants"
        constraints = [models.UniqueConstraint(fields=["conversation", "user"], name="one_member_per_conversation")]

    def __str__(self) -> str:
        return f"{self.user} · {self.conversation}"


class Message(models.Model):
    TEXT_MAX = 4000

    class Kind(models.TextChoices):
        TEXT = "text", "Texte"
        IMAGE = "image", "Photo"
        VIDEO = "video", "Vidéo"
        PDF = "pdf", "Document PDF"
        VOICE = "voice", "Message vocal"

    conversation = models.ForeignKey(Conversation, verbose_name="discussion", on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="auteur", on_delete=models.CASCADE, related_name="messages_sent")
    kind = models.CharField("type", max_length=5, choices=Kind.choices, default=Kind.TEXT)
    text = models.TextField("texte", max_length=TEXT_MAX, blank=True)
    attachment = models.FileField("pièce jointe", upload_to=attachment_upload_to, blank=True)
    attachment_name = models.CharField("nom du fichier", max_length=150, blank=True)
    attachment_size = models.PositiveIntegerField("taille (octets)", default=0)
    duration = models.PositiveSmallIntegerField("durée (s)", null=True, blank=True)
    reply_to = models.ForeignKey(
        "self", verbose_name="en réponse à", null=True, blank=True, on_delete=models.SET_NULL, related_name="replies"
    )
    edited_at = models.DateTimeField("modifié le", null=True, blank=True, db_index=True)
    created_at = models.DateTimeField("envoyé le", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "message"
        verbose_name_plural = "messages"
        ordering = ["created_at", "pk"]
        indexes = [models.Index(fields=["conversation", "created_at"])]

    def __str__(self) -> str:
        return f"{self.sender} · {self.preview}"

    @property
    def preview(self) -> str:
        if self.kind == self.Kind.TEXT:
            return self.text[:80]
        labels = {
            self.Kind.IMAGE: "📷 Photo",
            self.Kind.VIDEO: "🎬 Vidéo",
            self.Kind.PDF: "📄 Document",
            self.Kind.VOICE: "🎤 Message vocal",
        }
        label = labels.get(self.kind, "Pièce jointe")
        return f"{label} · {self.text[:60]}" if self.text else label

    def can_edit(self, user, now=None) -> bool:
        """Modification possible pendant 60 s, par l'auteur seul (RG06), pour un message avec texte."""
        now = now or timezone.now()
        return user.pk == self.sender_id and now - self.created_at <= EDIT_WINDOW and (self.kind == self.Kind.TEXT or bool(self.text))
