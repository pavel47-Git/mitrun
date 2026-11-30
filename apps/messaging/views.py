from datetime import datetime

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.decorators import member_required
from apps.core.http import is_ajax, json_error
from apps.core.ratelimit import rate_limit

from . import services
from .forms import EditForm, MessageForm
from .models import EDIT_WINDOW, VOICE_MAX_SECONDS, Conversation, Message
from .services import MessagingError
from .templatetags.messaging_tags import day_label

User = get_user_model()


def _conversation_for(request, pk) -> Conversation:
    conversation = get_object_or_404(Conversation.objects.select_related("community"), pk=pk)
    if not services.can_access(conversation, request.user):
        raise Http404
    return conversation


def _header(conversation: Conversation, user) -> dict:
    if conversation.is_direct:
        other = services.other_member(conversation, user)
        if other is None:
            return {"title": "Membre", "subtitle": "", "person": None, "link": None}
        return {
            "title": other.display_name,
            "subtitle": f"@{other.username}",
            "person": other,
            "link": reverse("profiles:detail", args=[other.username]),
        }
    community = conversation.community
    return {
        "title": community.name,
        "subtitle": f"{community.memberships.filter(status='active').count()} membres",
        "community": community,
        "link": community.get_absolute_url(),
    }


def _message_html(request, message: Message, conversation: Conversation, read_upto=None) -> str:
    return render_to_string(
        "messaging/_message.html",
        {"m": message, "conversation": conversation, "read_upto": read_upto, "edit_seconds": int(EDIT_WINDOW.total_seconds())},
        request=request,
    )


def _payload(request, message: Message, conversation: Conversation, read_upto=None) -> dict:
    local = timezone.localtime(message.created_at)
    return {
        "id": message.pk,
        "html": _message_html(request, message, conversation, read_upto),
        "day": local.date().isoformat(),
        "day_label": day_label(message.created_at),
        "mine": message.sender_id == request.user.pk,
    }


@member_required
def inbox(request):
    query = (request.GET.get("q") or "").strip()[:60]
    return render(
        request,
        "messaging/inbox.html",
        {"conversations": services.conversations_for(request.user, query), "query": query, "active": None},
    )


@member_required
def conversation_view(request, pk):
    conversation = _conversation_for(request, pk)
    services.mark_read(conversation, request.user)
    thread = services.thread(conversation)
    read_upto = services.read_upto(conversation, request.user)
    return render(
        request,
        "messaging/inbox.html",
        {
            "conversations": services.conversations_for(request.user),
            "active": conversation,
            "header": _header(conversation, request.user),
            "thread": thread,
            "has_older": len(thread) >= services.PAGE_SIZE,
            "read_upto": read_upto,
            "cursor": timezone.now().isoformat(),
            "last_id": thread[-1].pk if thread else 0,
            "edit_seconds": int(EDIT_WINDOW.total_seconds()),
            "voice_max": VOICE_MAX_SECONDS,
        },
    )


@member_required
def start(request, username):
    other = get_object_or_404(User, username=username, is_active=True)
    try:
        conversation = services.start_direct(request.user, other)
    except MessagingError as error:
        messages.info(request, str(error))
        return redirect("messaging:inbox")
    return redirect(conversation.get_absolute_url())


@member_required
@require_POST
@rate_limit("chat", by="user")
def send(request, pk):
    conversation = _conversation_for(request, pk)
    form = MessageForm(request.POST, request.FILES)
    if not form.is_valid():
        errors = form.non_field_errors() or [e for field in form.errors.values() for e in field]
        return json_error(errors[0] if errors else "Message invalide.")
    data = form.cleaned_data
    reply_to = None
    if data.get("reply_to"):
        reply_to = conversation.messages.filter(pk=data["reply_to"]).select_related("sender").first()
    try:
        message = services.send(
            conversation,
            request.user,
            text=data.get("text") or "",
            kind=data["kind"],
            upload=data["upload"],
            attachment_name=data["attachment_name"],
            attachment_size=data["attachment_size"],
            duration=data.get("duration") if data["kind"] == Message.Kind.VOICE else None,
            reply_to=reply_to,
        )
    except MessagingError as error:
        return json_error(str(error), status=403)
    message = Message.objects.select_related("sender", "sender__profile", "reply_to", "reply_to__sender").get(pk=message.pk)
    return JsonResponse({"ok": True, "message": _payload(request, message, conversation)})


@member_required
@require_GET
def poll(request, pk):
    """Rafraîchissement toutes les 2,5 s : nouveaux messages, messages modifiés, accusés de lecture."""
    conversation = _conversation_for(request, pk)
    try:
        after = int(request.GET.get("apres", 0))
    except ValueError:
        after = 0
    since = None
    if request.GET.get("depuis"):
        try:
            since = datetime.fromisoformat(request.GET["depuis"])
        except ValueError:
            since = None
    cursor = timezone.now()
    if request.GET.get("vu") == "1":
        services.mark_read(conversation, request.user)
    read_upto = services.read_upto(conversation, request.user)
    fresh = services.messages_after(conversation, after)
    edited = services.edited_since(conversation, since, after)
    return JsonResponse(
        {
            "ok": True,
            "messages": [_payload(request, m, conversation, read_upto) for m in fresh],
            "edited": [{"id": m.pk, "html": _message_html(request, m, conversation, read_upto)} for m in edited],
            "read_upto": read_upto.isoformat() if read_upto else "",
            "cursor": cursor.isoformat(),
            "unread": services.unread_total(request.user),
        }
    )


@member_required
@require_GET
def older(request, pk):
    conversation = _conversation_for(request, pk)
    try:
        before = int(request.GET.get("avant", 0))
    except ValueError:
        raise Http404
    thread = services.thread(conversation, before_id=before)
    read_upto = services.read_upto(conversation, request.user)
    return render(
        request,
        "messaging/_thread.html",
        {"thread": thread, "conversation": conversation, "read_upto": read_upto, "has_older": len(thread) >= services.PAGE_SIZE,
         "edit_seconds": int(EDIT_WINDOW.total_seconds())},
    )


@member_required
@require_POST
@rate_limit("chat", by="user")
def edit(request, message_pk):
    message = get_object_or_404(Message.objects.select_related("conversation"), pk=message_pk)
    conversation = _conversation_for(request, message.conversation_id)
    form = EditForm(request.POST)
    if not form.is_valid():
        return json_error(form.errors["text"][0])
    try:
        message = services.edit(message, request.user, form.cleaned_data["text"])
    except MessagingError as error:
        return json_error(str(error), status=403)
    message = Message.objects.select_related("sender", "sender__profile", "reply_to", "reply_to__sender").get(pk=message.pk)
    return JsonResponse({"ok": True, "id": message.pk, "html": _message_html(request, message, conversation)})


@member_required
@require_GET
def conversation_list(request):
    active = None
    if request.GET.get("actif"):
        active = Conversation.objects.filter(pk=request.GET["actif"]).first()
    return render(
        request,
        "messaging/_conversation_list.html",
        {"conversations": services.conversations_for(request.user, request.GET.get("q", "")), "active": active},
    )


@member_required
@require_GET
def member_search(request):
    return render(request, "messaging/_member_results.html", {"members": services.search_members(request.user, request.GET.get("q", ""))})


@member_required
@require_GET
def unread(request):
    if not is_ajax(request):
        return redirect("messaging:inbox")
    return JsonResponse({"unread": services.unread_total(request.user)})
