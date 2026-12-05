from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts.decorators import member_required
from apps.core.assets import mono_class
from apps.core.audit import audit
from apps.core.http import is_ajax, json_error, wants_json
from apps.core.modal import panel_done, render_panel
from apps.core.models import AuditLog
from apps.core.ratelimit import rate_limit

from . import services
from .forms import CommentForm, PostForm, ShareForm, StoryForm
from .models import STORY_REACTIONS, Comment, Post, Story
from .services import PostError

User = get_user_model()
SHEETS = ("css/social.css",)
PROFILE_TABS = (("publications", "Publications"), ("photos", "Photos"), ("videos", "Vidéos"), ("offres", "Offres pro"))


def _page(request) -> int:
    try:
        return max(1, int(request.GET.get("page", 1)))
    except (TypeError, ValueError):
        return 1


def _visible_post(request, pk) -> Post:
    post = get_object_or_404(services.with_relations(Post.objects.all()), pk=pk)
    owner_or_staff = request.user.is_authenticated and (request.user.pk == post.author_id or request.user.is_staff)
    if (post.is_hidden or not post.author.is_active) and not owner_or_staff:
        raise Http404
    return post


# --- Fil -----------------------------------------------------------------------------------------------


def feed(request):
    tab = request.GET.get("onglet") or "pour-toi"
    if tab not in dict(services.TABS):
        tab = "pour-toi"
    page = services.feed_page(request, tab, _page(request))
    next_url = f"{reverse('posts:feed')}?onglet={tab}&page={page['next_page']}" if page["next_page"] else ""
    if is_ajax(request) and request.GET.get("fragment"):
        return render(request, "posts/_post_list.html", {"posts": page["posts"], "next_url": next_url})
    return render(
        request,
        "posts/feed.html",
        {
            "tab": tab,
            "tabs": services.TABS,
            "posts": page["posts"],
            "next_url": next_url,
            "rail": services.story_rail(request),
            "suggestions": services.suggestions(request.user),
        },
    )


def post_detail(request, pk):
    post = _visible_post(request, pk)
    services.decorate([post], request.user)
    return render(
        request,
        "posts/detail.html",
        {"post": post, "comments": services.comment_threads(post, request.user), "comment_form": CommentForm(), "detail": True},
    )


@member_required
def mine(request):
    return redirect(reverse("profiles:detail", args=[request.user.username]) + "#publications")


def profile_tab(request, username, tab):
    member = get_object_or_404(User, username=username, is_active=True)
    if tab not in dict(PROFILE_TABS):
        raise Http404
    page = services.profile_page(request.user, member, tab, _page(request))
    next_url = (
        f"{reverse('posts:profile_tab', args=[member.username, tab])}?page={page['next_page']}" if page["next_page"] else ""
    )
    template = "posts/_media_grid.html" if tab in ("photos", "videos") else "posts/_post_list.html"
    return render(request, template, {**page, "next_url": next_url, "member": member, "tab": tab})


# --- Publier, modifier, supprimer, partager ----------------------------------------------------------------


@member_required
@require_http_methods(["GET", "POST"])
@rate_limit("posts", by="user")
def post_create(request):
    form = PostForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            post = services.create_post(
                author=request.user,
                text=form.cleaned_data["text"],
                kind=form.cleaned_data["kind"],
                link=form.cleaned_data["link"],
                media=form.cleaned_data["media"],
            )
        except PostError as error:
            form.add_error(None, str(error))
        else:
            audit(AuditLog.Action.CREATE, request=request, target=post, message="Publication")
            return panel_done(
                request, message="C'est en ligne !", redirect=f"{reverse('posts:feed')}?onglet=recent", fallback=post.get_absolute_url()
            )
    return render_panel(
        request, "posts/_composer.html", {"form": form, "post": None}, title="Publier", sheets=SHEETS,
        status=400 if request.method == "POST" else 200,
    )


@member_required
@require_http_methods(["GET", "POST"])
def post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    initial = {"text": post.text, "kind": post.kind, "link": services.link_value(post)}
    form = PostForm(request.POST or None, user=request.user, editing=post, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            services.update_post(post, request.user, text=form.cleaned_data["text"], kind=form.cleaned_data["kind"], link=form.cleaned_data["link"])
        except PostError as error:
            form.add_error(None, str(error))
        else:
            return panel_done(request, message="Publication modifiée.", reload=True, fallback=post.get_absolute_url())
    return render_panel(
        request, "posts/_composer.html", {"form": form, "post": post}, title="Modifier la publication", sheets=SHEETS,
        status=400 if request.method == "POST" else 200,
    )


@member_required
@require_http_methods(["GET", "POST"])
def post_delete(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.author_id != request.user.pk and not request.user.is_staff:
        raise Http404
    if request.method == "POST":
        services.delete_post(post, request.user)
        audit(AuditLog.Action.DELETE, request=request, target=post, message="Publication supprimée")
        return panel_done(request, message="Publication supprimée.", reload=True, fallback=reverse("posts:feed"))
    return render_panel(request, "posts/_confirm_delete.html", {"post": post}, title="Supprimer la publication", sheets=SHEETS)


@member_required
@require_http_methods(["GET", "POST"])
@rate_limit("posts", by="user")
def post_share(request, pk):
    post = _visible_post(request, pk)
    original = post.shared_from if post.is_share else post
    if original is None:
        raise Http404
    form = ShareForm(request.POST or None)
    error = ""
    if request.method == "POST" and form.is_valid():
        try:
            services.share_post(post, request.user, form.cleaned_data["text"])
        except PostError as exc:
            error = str(exc)
        else:
            return panel_done(request, message="Publication repartagée sur ton profil.", fallback=reverse("posts:feed") + "?onglet=recent")
    services.decorate([original], request.user)
    return render_panel(
        request, "posts/_share.html", {"form": form, "original": original, "post": post, "error": error},
        title="Partager", sheets=SHEETS, status=400 if error else 200,
    )


# --- J'aime ------------------------------------------------------------------------------------------------


@member_required
@require_POST
@rate_limit("likes", by="user")
def post_like(request, pk):
    post = _visible_post(request, pk)
    liked, count = services.toggle_like(post, request.user)
    if is_ajax(request):
        return JsonResponse({"ok": True, "liked": liked, "count": count})
    return redirect(post.get_absolute_url())


@member_required
@require_POST
@rate_limit("likes", by="user")
def comment_like(request, pk):
    comment = get_object_or_404(Comment, pk=pk, is_hidden=False)
    liked, count = services.toggle_comment_like(comment, request.user)
    if is_ajax(request):
        return JsonResponse({"ok": True, "liked": liked, "count": count})
    return redirect(services.comment_url(comment))


# --- Commentaires -----------------------------------------------------------------------------------------


@require_GET
def comments_fragment(request, pk):
    post = _visible_post(request, pk)
    return render(
        request,
        "posts/_comments.html",
        {"post": post, "comments": services.comment_threads(post, request.user), "comment_form": CommentForm()},
    )


@member_required
@require_POST
@rate_limit("comments", by="user")
def comment_create(request, pk):
    post = _visible_post(request, pk)
    form = CommentForm(request.POST)
    if not form.is_valid():
        message = form.errors.get("text", ["Commentaire invalide."])[0]
        if is_ajax(request):
            return json_error(message)
        messages.error(request, message)
        return redirect(post.get_absolute_url())
    reply_to = None
    if form.cleaned_data.get("reply_to"):
        reply_to = Comment.objects.filter(pk=form.cleaned_data["reply_to"], post=post).select_related("author").first()
    try:
        comment = services.add_comment(post=post, author=request.user, text=form.cleaned_data["text"], reply_to=reply_to)
    except PostError as error:
        if is_ajax(request):
            return json_error(str(error))
        messages.error(request, str(error))
        return redirect(post.get_absolute_url())
    if not is_ajax(request):
        return redirect(services.comment_url(comment))
    comment.liked = False
    comment.can_delete = True
    comment.visible_replies = []
    html = render_to_string(
        "posts/_comment.html", {"comment": comment, "post": post, "is_reply": comment.parent_id is not None}, request=request
    )
    count = Post.objects.values_list("comment_count", flat=True).get(pk=post.pk)
    return JsonResponse({"ok": True, "html": html, "parent": comment.parent_id, "count": count})


@member_required
@require_POST
def comment_delete(request, pk):
    comment = get_object_or_404(Comment.objects.select_related("post"), pk=pk)
    try:
        count = services.delete_comment(comment, request.user)
    except PostError as error:
        return json_error(str(error), status=403) if is_ajax(request) else redirect(comment.post.get_absolute_url())
    if is_ajax(request):
        return JsonResponse({"ok": True, "count": count})
    messages.info(request, "Commentaire supprimé.")
    return redirect(comment.post.get_absolute_url())


# --- Stories ---------------------------------------------------------------------------------------------------


def _person(user) -> dict:
    profile = getattr(user, "profile", None)
    avatar = profile.avatar.url if profile is not None and profile.avatar else ""
    return {
        "username": user.username,
        "name": user.display_name,
        "initials": user.initials,
        "avatar": avatar,
        # Noir et blanc choisi par l'équipe (back-office) : appliqué par le lecteur de stories.
        "avatar_mono": bool(avatar) and mono_class(profile.avatar) != "",
        "url": reverse("profiles:detail", args=[user.username]),
    }


def _when(moment) -> str:
    delta = timezone.now() - moment
    if delta.total_seconds() < 3600:
        return f"il y a {max(1, int(delta.total_seconds() // 60))} min"
    if delta.days < 1:
        return f"il y a {int(delta.total_seconds() // 3600)} h"
    return date_format(timezone.localtime(moment), "j F")


@require_GET
def story_feed(request, username):
    """Stories d'un membre pour le lecteur (JSON). ?mur=1 : toutes, y compris les expirées."""
    author = get_object_or_404(User.objects.select_related("profile"), username=username, is_active=True)
    wall = request.GET.get("mur") == "1"
    stories = services.stories_of(author, request.user, wall=wall)
    is_owner = request.user.is_authenticated and request.user.pk == author.pk
    reactions = {}
    views = {}
    if request.user.is_authenticated and stories:
        ids = [s.pk for s in stories]
        reactions = dict(request.user.story_reactions.filter(story_id__in=ids).values_list("story_id", "emoji"))
        if is_owner:
            from django.db.models import Count

            views = dict(Story.objects.filter(pk__in=ids).annotate(n=Count("views")).values_list("pk", "n"))
    return JsonResponse(
        {
            "author": _person(author),
            "is_owner": is_owner,
            "can_react": request.user.is_authenticated and not is_owner,
            "reactions": list(STORY_REACTIONS),
            "stories": [
                {
                    "id": story.pk,
                    "kind": story.kind,
                    "url": story.media.url if story.media else "",
                    "text": story.text,
                    "background": story.background,
                    "overlays": story.overlays or [],
                    "duration": story.duration,
                    "when": _when(story.created_at),
                    "expired": not story.is_active,
                    "reaction": reactions.get(story.pk, ""),
                    "views": views.get(story.pk, 0),
                    "view_url": reverse("posts:story_view", args=[story.pk]),
                    "react_url": reverse("posts:story_react", args=[story.pk]),
                    "viewers_url": reverse("posts:story_viewers", args=[story.pk]) if is_owner else "",
                    "delete_url": reverse("posts:story_delete", args=[story.pk]) if is_owner or request.user.is_staff else "",
                    "report_url": reverse("reports:create", args=["story", story.pk]) if request.user.is_authenticated and not is_owner else "",
                }
                for story in stories
            ],
        }
    )


@require_POST
def story_view(request, pk):
    story = get_object_or_404(Story, pk=pk, is_hidden=False)
    services.mark_viewed(request, story)
    return JsonResponse({"ok": True})


@member_required
@require_POST
@rate_limit("likes", by="user")
def story_react(request, pk):
    story = get_object_or_404(Story.objects.select_related("author"), pk=pk, is_hidden=False)
    try:
        reaction = services.react(story, request.user, request.POST.get("emoji", ""))
    except PostError as error:
        return json_error(str(error))
    return JsonResponse({"ok": True, "emoji": reaction.emoji, "message": f"Réaction {reaction.emoji} envoyée."})


@member_required
@require_GET
def story_viewers(request, pk):
    story = get_object_or_404(Story, pk=pk, author=request.user)
    viewers = services.story_viewers(story)
    return JsonResponse(
        {
            "count": len(viewers),
            "viewers": [{**_person(row["user"]), "reaction": row["reaction"], "when": _when(row["at"])} for row in viewers],
        }
    )


@member_required
@require_POST
def story_delete(request, pk):
    story = get_object_or_404(Story, pk=pk)
    try:
        services.delete_story(story, request.user)
    except PostError as error:
        return json_error(str(error), status=403)
    return JsonResponse({"ok": True, "message": "Story supprimée."})


@member_required
@require_http_methods(["GET", "POST"])
@rate_limit("stories", by="user")
def story_create(request):
    form = StoryForm(request.POST or None, request.FILES or None)
    # L'éditeur plein écran (story-editor.js) demande du JSON : ni rechargement, ni fragment HTML.
    editor = request.method == "POST" and wants_json(request)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            story = services.create_story(
                author=request.user, kind=data["kind"], upload=data.get("media"), text=data.get("text", ""),
                background=data["background"], duration=data.get("duration"), overlays=data.get("overlays") or [],
            )
        except PostError as error:
            form.add_error(None, str(error))
        else:
            if editor:
                return JsonResponse(
                    {
                        "ok": True,
                        "message": "Ta story est en ligne pour 24 h.",
                        "story": {"id": story.pk, "kind": story.kind, "url": story.media.url if story.media else ""},
                        "username": request.user.username,
                    }
                )
            return panel_done(request, message="Ta story est en ligne pour 24 h.", reload=True, fallback=reverse("posts:feed"))
    if editor:
        errors = [str(message) for messages_ in form.errors.values() for message in messages_]
        return json_error(errors[0] if errors else "Publication impossible. Réessaie.", errors=errors)
    return render_panel(
        request, "posts/_story_form.html", {"form": form}, title="Nouvelle story", sheets=SHEETS,
        status=400 if request.method == "POST" else 200,
    )
