"""
Messagerie privée et de groupe (cahier des charges 8.2, RG06) :
- discussion privée unique par paire de membres ; chat de groupe par communauté ;
- texte, photo (5 Mo), vidéo (30 Mo), PDF (10 Mo), message vocal (2 min) ;
- réponse à un message précis ;
- modification pendant 60 s par l'auteur seul, mention « modifié » ;
- non-lus et accusés de lecture ✓✓ (discussions privées) via last_read_at.
"""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.urls import reverse
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Conversation, ConversationMember, Message

PAGE_SIZE = 60


class MessagingError(Exception):
    pass


# --- Participants et accès ---------------------------------------------------------------


def add_member(conversation: Conversation, user) -> ConversationMember:
    member, _ = ConversationMember.objects.get_or_create(
        conversation=conversation, user=user, defaults={"last_read_at": timezone.now()}
    )
    return member


def remove_member(conversation: Conversation, user) -> None:
    ConversationMember.objects.filter(conversation=conversation, user=user).delete()


def can_access(conversation: Conversation, user) -> bool:
    if not user.is_authenticated:
        return False
    if not ConversationMember.objects.filter(conversation=conversation, user=user).exists():
        return False
    if conversation.kind == Conversation.Kind.COMMUNITY:
        community = conversation.community
        return bool(
            community
            and community.is_active
            and community.memberships.filter(user=user, status="active").exists()
        )
    return True


@transaction.atomic
def start_direct(user, other) -> Conversation:
    if user.pk == other.pk:
        raise MessagingError("Tu ne peux pas t'écrire à toi-même.")
    if not other.is_active:
        raise MessagingError("Ce membre n'est plus actif sur MITRUN.")
    conversation, _ = Conversation.objects.get_or_create(
        direct_key=Conversation.key_for(user, other), defaults={"kind": Conversation.Kind.DIRECT}
    )
    add_member(conversation, user)
    add_member(conversation, other)
    return conversation


def other_member(conversation: Conversation, user):
    member = conversation.memberships.exclude(user=user).select_related("user", "user__profile").first()
    return member.user if member else None


# --- Liste des discussions et non-lus -----------------------------------------------------------


def conversations_for(user, query: str = "") -> list[Conversation]:
    last = Message.objects.filter(conversation=OuterRef("pk")).order_by("-created_at", "-pk")
    # Imbriquée dans la sous-requête des messages : OuterRef vise la discussion du message.
    my_read = ConversationMember.objects.filter(conversation=OuterRef("conversation"), user=user).values("last_read_at")[:1]
    unread = (
        Message.objects.filter(conversation=OuterRef("pk"))
        .exclude(sender=user)
        .filter(Q(created_at__gt=Subquery(my_read)))
        .order_by()
        .values("conversation")
        .annotate(n=Count("pk"))
        .values("n")
    )
    conversations = (
        Conversation.objects.filter(memberships__user=user)
        .filter(Q(kind=Conversation.Kind.DIRECT) | Q(community__is_active=True, community__memberships__user=user, community__memberships__status="active"))
        .select_related("community")
        .annotate(
            last_text=Subquery(last.values("pk")[:1]),
            unread=Subquery(unread),
        )
        .order_by(F("last_message_at").desc(nulls_last=True), "-created_at")
        .distinct()
    )
    conversations = list(conversations)
    last_ids = [c.last_text for c in conversations if c.last_text]
    last_messages = {m.pk: m for m in Message.objects.filter(pk__in=last_ids).select_related("sender")}
    direct_ids = [c.pk for c in conversations if c.is_direct]
    others = {
        m.conversation_id: m.user
        for m in ConversationMember.objects.filter(conversation_id__in=direct_ids).exclude(user=user).select_related("user", "user__profile")
    }
    result = []
    needle = query.strip().lower()
    for conversation in conversations:
        conversation.last = last_messages.get(conversation.last_text)
        conversation.unread = conversation.unread or 0
        conversation.other = others.get(conversation.pk)
        if conversation.is_direct:
            if conversation.other is None:
                continue
            conversation.title = conversation.other.display_name
            conversation.subtitle = f"@{conversation.other.username}"
        else:
            conversation.title = conversation.community.name
            conversation.subtitle = "Communauté"
        if needle and needle not in conversation.title.lower() and needle not in conversation.subtitle.lower():
            continue
        result.append(conversation)
    return result


def unread_total(user) -> int:
    """Nombre de discussions avec des messages non lus (badge de l'en-tête)."""
    if not user.is_authenticated:
        return 0
    return sum(1 for c in conversations_for(user) if c.unread)


@transaction.atomic
def mark_read(conversation: Conversation, user) -> None:
    ConversationMember.objects.filter(conversation=conversation, user=user).update(last_read_at=timezone.now())


def read_upto(conversation: Conversation, user):
    """Date de dernière lecture de l'autre participant d'une discussion privée (accusés ✓✓)."""
    if not conversation.is_direct:
        return None
    return (
        ConversationMember.objects.filter(conversation=conversation).exclude(user=user).values_list("last_read_at", flat=True).first()
    )


# --- Messages ---------------------------------------------------------------------------------


def thread(conversation: Conversation, before_id: int | None = None) -> list[Message]:
    messages = conversation.messages.select_related("sender", "sender__profile", "reply_to", "reply_to__sender")
    if before_id:
        messages = messages.filter(pk__lt=before_id)
    return list(reversed(list(messages.order_by("-created_at", "-pk")[:PAGE_SIZE])))


def messages_after(conversation: Conversation, after_id: int) -> list[Message]:
    return list(
        conversation.messages.filter(pk__gt=after_id)
        .select_related("sender", "sender__profile", "reply_to", "reply_to__sender")
        .order_by("created_at", "pk")[:200]
    )


def edited_since(conversation: Conversation, since, up_to_id: int) -> list[Message]:
    if since is None:
        return []
    return list(
        conversation.messages.filter(edited_at__gt=since, pk__lte=up_to_id)
        .select_related("sender", "sender__profile", "reply_to", "reply_to__sender")
    )


@transaction.atomic
def send(
    conversation: Conversation,
    sender,
    *,
    text: str = "",
    kind: str = Message.Kind.TEXT,
    upload=None,
    attachment_name: str = "",
    attachment_size: int = 0,
    duration: int | None = None,
    reply_to: Message | None = None,
) -> Message:
    if not can_access(conversation, sender):
        raise MessagingError("Tu ne participes pas à cette discussion.")
    text = text.strip()
    if kind == Message.Kind.TEXT and not text:
        raise MessagingError("Ton message est vide.")
    if reply_to is not None and reply_to.conversation_id != conversation.pk:
        reply_to = None
    now = timezone.now()
    # Date du dernier message relue en base, sous verrou (l'objet reçu peut être ancien).
    previous_last = Conversation.objects.select_for_update().values_list("last_message_at", flat=True).get(pk=conversation.pk)
    message = Message(
        conversation=conversation,
        sender=sender,
        kind=kind,
        text=text[: Message.TEXT_MAX],
        attachment_name=attachment_name[:150],
        attachment_size=attachment_size,
        duration=duration,
        reply_to=reply_to,
    )
    if upload is not None:
        message.attachment.save(upload.name, upload, save=False)
    message.save()
    Conversation.objects.filter(pk=conversation.pk).update(last_message_at=now)
    ConversationMember.objects.filter(conversation=conversation, user=sender).update(last_read_at=now)

    if conversation.is_direct:
        recipient = other_member(conversation, sender)
        if recipient is not None:
            read = ConversationMember.objects.filter(conversation=conversation, user=recipient).values_list("last_read_at", flat=True).first()
            # Une notification par vague de messages : seulement si tout était lu jusque-là.
            if previous_last is None or read is None or read >= previous_last:
                notify(
                    recipient,
                    Notification.Kind.NEW_MESSAGE,
                    f"Nouveau message de {sender.display_name}",
                    message.preview,
                    url=reverse("messaging:conversation", args=[conversation.pk]),
                )
    return message


@transaction.atomic
def edit(message: Message, user, text: str) -> Message:
    message = Message.objects.select_for_update().get(pk=message.pk)
    if message.sender_id != user.pk:
        raise MessagingError("Seul l'auteur peut modifier ce message.")
    if not message.can_edit(user):
        raise MessagingError("Un message ne se modifie que pendant 1 minute après l'envoi.")
    text = text.strip()
    if not text and message.kind == Message.Kind.TEXT:
        raise MessagingError("Le message ne peut pas être vide.")
    if text == message.text:
        return message
    message.text = text[: Message.TEXT_MAX]
    message.edited_at = timezone.now()
    message.save(update_fields=["text", "edited_at"])
    return message


def search_members(user, query: str, limit: int = 8):
    """Membres à qui écrire (nouvelle discussion)."""
    query = query.strip()
    if len(query) < 2:
        return []
    return list(
        get_user_model()
        .objects.filter(is_active=True)
        .exclude(pk=user.pk)
        .filter(Q(username__icontains=query) | Q(profile__display_name__icontains=query))
        .select_related("profile")[:limit]
    )
