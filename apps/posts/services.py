"""
Publications, fil, commentaires et stories (cahier des charges 5.3 et 5.4, RG04, RG05).
"""

from datetime import timedelta

from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Prefetch, Q
from django.db.models.functions import Greatest, Length
from django.urls import reverse
from django.utils import timezone

from apps.finance.models import BoostSubscription
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.profiles.models import Follow

from . import ranking
from .models import STORY_REACTIONS, Comment, CommentLike, Post, PostLike, PostMedia, Story, StoryReaction, StoryView

PAGE_SIZE = 10
WINDOW_SIZE = 400
WINDOW_DAYS = 30
AFFINITY_DAYS = 90
OLDER_LIMIT = 600
FEED_CACHE_SECONDS = 600
RAIL_LIMIT = 30
SESSION_SEEN_KEY = "seen_stories"

TABS = (
    ("pour-toi", "Pour toi"),
    ("recent", "Récent"),
    ("abonnements", "Abonnements"),
    ("offres", "Offres pro"),
)


class PostError(Exception):
    pass


# --- Visibilité et chargement groupé -----------------------------------------------------------------


def visible_posts():
    return Post.objects.filter(is_hidden=False, author__is_active=True)


def with_relations(queryset):
    """Préchargement de tout ce qu'affiche une carte (une requête par relation, pas par publication)."""
    return queryset.select_related(
        "author", "author__profile",
        "shared_from", "shared_from__author", "shared_from__author__profile",
        "product", "product__shop", "facility", "offer",
        "shared_from__product", "shared_from__product__shop", "shared_from__facility", "shared_from__offer",
    ).prefetch_related("media", "shared_from__media")


def boosted_user_ids(user_ids) -> set[int]:
    now = timezone.now()
    return set(
        BoostSubscription.objects.filter(
            user_id__in=set(user_ids), is_cancelled=False, starts_at__lte=now, ends_at__gt=now
        ).values_list("user_id", flat=True)
    )


def _cta(post: Post, available: dict) -> dict | None:
    """Bouton d'achat d'une offre pro : Acheter, Réserver ou S'abonner, avec le prix affiché."""
    if not post.is_offer:
        return None
    if post.product_id:
        ok = post.product_id in available["products"]
        return {
            "label": "Acheter", "available": ok, "price": post.product.price, "unit": "",
            "url": f"{reverse('marketplace:checkout')}?produit={post.product_id}&quantite=1" if ok else "",
            "detail_url": post.product.get_absolute_url(), "title": post.product.name, "kind": "Produit",
        }
    if post.facility_id:
        ok = post.facility_id in available["facilities"]
        return {
            "label": "Réserver", "available": ok, "price": post.facility.hourly_price, "unit": " / h",
            "url": post.facility.get_absolute_url() + "#reserver" if ok else "",
            "detail_url": post.facility.get_absolute_url(), "title": post.facility.name, "kind": "Espace",
        }
    if post.offer_id:
        ok = post.offer_id in available["offers"]
        return {
            "label": "S'abonner", "available": ok, "price": post.offer.price, "unit": "",
            "url": post.offer.get_absolute_url() if ok else "",
            "detail_url": post.offer.get_absolute_url(), "title": post.offer.title, "kind": post.offer.get_kind_display(),
        }
    return {"label": "", "available": False, "price": None, "unit": "", "url": "", "detail_url": "", "title": "", "kind": ""}


def decorate(posts, user, sponsored_ids: set[int] | None = None) -> list[Post]:
    """Ajoute aux publications d'une page : j'aime du membre, mention Sponsorisé, bouton d'offre."""
    from apps.facilities.models import Facility
    from apps.marketplace.services import visible_products
    from apps.offers.services import visible_offers

    posts = list(posts)
    everything = posts + [p.shared_from for p in posts if p.shared_from_id and p.shared_from]
    liked = set()
    if user.is_authenticated and everything:
        liked = set(PostLike.objects.filter(user=user, post__in=everything).values_list("post_id", flat=True))
    available = {
        "products": set(visible_products().filter(pk__in={p.product_id for p in everything if p.product_id}).values_list("pk", flat=True)),
        "facilities": set(
            Facility.objects.filter(pk__in={p.facility_id for p in everything if p.facility_id}, status=Facility.Status.PUBLISHED).values_list("pk", flat=True)
        ),
        "offers": set(visible_offers().filter(pk__in={p.offer_id for p in everything if p.offer_id}).values_list("pk", flat=True)),
    }
    boosted = boosted_user_ids(p.author_id for p in everything if p.is_offer)
    for post in everything:
        post.liked = post.pk in liked
        post.cta = _cta(post, available)
        if sponsored_ids is None:
            post.sponsored = post.is_offer and post.author_id in boosted
        else:
            post.sponsored = post.pk in sponsored_ids
        post.can_edit = user.is_authenticated and user.pk == post.author_id
        post.can_delete = post.can_edit or (user.is_authenticated and user.is_staff)
        post.original_visible = bool(post.shared_from_id and post.shared_from and not post.shared_from.is_hidden)
    return posts


# --- Fil ------------------------------------------------------------------------------------------------


def _for_you(user) -> tuple[list[int], set[int]]:
    now = timezone.now()
    window = list(
        visible_posts()
        .filter(created_at__gte=now - timedelta(days=WINDOW_DAYS))
        .annotate(text_length=Length("text"), has_media=Exists(PostMedia.objects.filter(post=OuterRef("pk"))))
        .order_by("-created_at")
        .values("pk", "author_id", "created_at", "like_count", "comment_count", "share_count", "text_length", "has_media", "kind")[:WINDOW_SIZE]
    )
    boosted = boosted_user_ids(row["author_id"] for row in window if row["kind"] == Post.Kind.OFFER)
    follows, liked, commented = set(), {}, {}
    if user.is_authenticated:
        since = now - timedelta(days=AFFINITY_DAYS)
        follows = set(Follow.objects.filter(follower=user).values_list("following_id", flat=True))
        liked = dict(
            PostLike.objects.filter(user=user, created_at__gte=since)
            .values("post__author_id").annotate(n=Count("id")).values_list("post__author_id", "n")
        )
        commented = dict(
            Comment.objects.filter(author=user, created_at__gte=since)
            .values("post__author_id").annotate(n=Count("id")).values_list("post__author_id", "n")
        )
    candidates = [
        ranking.Candidate(
            pk=row["pk"],
            author_id=row["author_id"],
            age_hours=(now - row["created_at"]).total_seconds() / 3600,
            likes=row["like_count"],
            comments=row["comment_count"],
            shares=row["share_count"],
            has_media=row["has_media"],
            text_length=row["text_length"] or 0,
            is_offer=row["kind"] == Post.Kind.OFFER,
            sponsored=row["kind"] == Post.Kind.OFFER and row["author_id"] in boosted,
            follows_author=row["author_id"] in follows,
            liked_author=liked.get(row["author_id"], 0),
            commented_author=commented.get(row["author_id"], 0),
        )
        for row in window
    ]
    ranked = ranking.rank(candidates)
    ranked_ids = [c.pk for c in ranked]
    # Au-delà de la fenêtre : les publications plus anciennes, par date.
    older = list(visible_posts().exclude(pk__in=ranked_ids).order_by("-created_at").values_list("pk", flat=True)[:OLDER_LIMIT])
    return ranked_ids + older, {c.pk for c in ranked if c.sponsored}


def _cache_key(request) -> str:
    if request.user.is_authenticated:
        return f"posts:pour-toi:u{request.user.pk}"
    if not request.session.session_key:
        request.session.save()
    return f"posts:pour-toi:s{request.session.session_key}"


def feed_page(request, tab: str, page: int) -> dict:
    """Publications d'une page du fil (10 par page) et numéro de la page suivante."""
    user = request.user
    page = max(1, page)
    sponsored_ids = None
    if tab == "pour-toi":
        key = _cache_key(request)
        cached = None if page == 1 else cache.get(key)
        if cached is None:
            cached = _for_you(user)
            cache.set(key, cached, FEED_CACHE_SECONDS)
        ids, sponsored_ids = cached
        page_ids = ids[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]
        by_pk = {p.pk: p for p in with_relations(visible_posts().filter(pk__in=page_ids))}
        posts = [by_pk[pk] for pk in page_ids if pk in by_pk]
        has_next = len(ids) > page * PAGE_SIZE
    else:
        queryset = visible_posts()
        if tab == "abonnements":
            if not user.is_authenticated:
                return {"posts": [], "next_page": None}
            followed = Follow.objects.filter(follower=user).values("following_id")
            queryset = queryset.filter(Q(author__in=followed) | Q(author=user))
        elif tab == "offres":
            queryset = queryset.filter(kind=Post.Kind.OFFER)
        chunk = list(with_relations(queryset.order_by("-created_at"))[(page - 1) * PAGE_SIZE : page * PAGE_SIZE + 1])
        has_next = len(chunk) > PAGE_SIZE
        posts = chunk[:PAGE_SIZE]
    return {"posts": decorate(posts, user, sponsored_ids), "next_page": page + 1 if has_next else None}


def profile_page(viewer, member, tab: str, page: int) -> dict:
    """Onglets du profil : publications, photos, vidéos, offres pro."""
    page = max(1, page)
    if tab in ("photos", "videos"):
        kind = PostMedia.Kind.IMAGE if tab == "photos" else PostMedia.Kind.VIDEO
        media = list(
            PostMedia.objects.filter(post__author=member, post__is_hidden=False, kind=kind)
            .select_related("post").order_by("-post__created_at", "position")[(page - 1) * 18 : page * 18 + 1]
        )
        return {"media": media[:18], "posts": [], "next_page": page + 1 if len(media) > 18 else None}
    queryset = visible_posts().filter(author=member)
    if tab == "offres":
        queryset = queryset.filter(kind=Post.Kind.OFFER)
    chunk = list(with_relations(queryset.order_by("-created_at"))[(page - 1) * PAGE_SIZE : page * PAGE_SIZE + 1])
    return {
        "posts": decorate(chunk[:PAGE_SIZE], viewer),
        "media": [],
        "next_page": page + 1 if len(chunk) > PAGE_SIZE else None,
    }


def suggestions(user, limit: int = 5):
    """Membres à suivre : les plus suivis, hors ceux que le membre suit déjà."""
    from django.contrib.auth import get_user_model

    members = get_user_model().objects.filter(is_active=True).select_related("profile")
    if user.is_authenticated:
        members = members.exclude(pk=user.pk).exclude(pk__in=Follow.objects.filter(follower=user).values("following_id"))
    return list(members.annotate(followers=Count("follower_links")).order_by("-followers", "-date_joined")[:limit])


# --- Offres pro liées -------------------------------------------------------------------------------------


def link_choices(user) -> list[tuple[str, list[tuple[str, str]]]]:
    """Ce qu'un pro peut mettre en avant : ses produits, ses espaces publiés, ses forfaits proposés."""
    from apps.facilities.models import Facility
    from apps.marketplace.services import visible_products
    from apps.offers.services import visible_offers

    groups = []
    products = [(f"product:{p.pk}", f"{p.name} · {p.price} XAF") for p in visible_products().filter(shop__owner=user).order_by("name")]
    if products:
        groups.append(("Mes produits (bouton Acheter)", products))
    facilities = [
        (f"facility:{f.pk}", f"{f.name} · {f.hourly_price} XAF / h")
        for f in Facility.objects.filter(manager=user, status=Facility.Status.PUBLISHED).order_by("name")
    ]
    if facilities:
        groups.append(("Mes espaces (bouton Réserver)", facilities))
    offers = [(f"offer:{o.pk}", f"{o.title} · {o.price} XAF") for o in visible_offers().filter(owner=user).order_by("title")]
    if offers:
        groups.append(("Mes forfaits (bouton S'abonner)", offers))
    return groups


def resolve_link(user, value: str) -> dict:
    """« product:12 » → {"product_id": 12, …}, après vérification que l'objet appartient au pro."""
    allowed = {key for _, options in link_choices(user) for key, _ in options}
    if value not in allowed:
        raise PostError("Choisis un de tes produits, espaces ou forfaits.")
    kind, pk = value.split(":")
    return {"product_id": None, "facility_id": None, "offer_id": None, f"{kind}_id": int(pk)}


def link_value(post: Post) -> str:
    if post.product_id:
        return f"product:{post.product_id}"
    if post.facility_id:
        return f"facility:{post.facility_id}"
    if post.offer_id:
        return f"offer:{post.offer_id}"
    return ""


# --- Publier, modifier, supprimer ------------------------------------------------------------------------


def _delete_files(files) -> None:
    def remove():
        for field in files:
            if field and field.name:
                field.storage.delete(field.name)

    transaction.on_commit(remove)


@transaction.atomic
def create_post(*, author, text: str, kind: str = Post.Kind.NEWS, link: str = "", media=()) -> Post:
    """media : liste de (ContentFile ou fichier, type « image » ou « video »), déjà contrôlés."""
    text = text.strip()
    if not text and not media:
        raise PostError("Écris un texte ou ajoute une photo ou une vidéo.")
    if len(media) > Post.MAX_MEDIA:
        raise PostError(f"{Post.MAX_MEDIA} photos ou vidéos au maximum.")
    links = {"product_id": None, "facility_id": None, "offer_id": None}
    if kind == Post.Kind.OFFER:
        links = resolve_link(author, link)
    post = Post.objects.create(author=author, text=text, kind=kind if kind in Post.Kind.values else Post.Kind.NEWS, **links)
    for position, (upload, media_kind) in enumerate(media):
        item = PostMedia(post=post, kind=media_kind, position=position)
        item.file.save(upload.name, upload, save=False)
        item.save()
    return post


@transaction.atomic
def update_post(post: Post, user, *, text: str, kind: str, link: str = "") -> Post:
    post = Post.objects.select_for_update().get(pk=post.pk)
    if post.author_id != user.pk:
        raise PostError("Seul l'auteur peut modifier cette publication.")
    text = text.strip()
    if not text and not post.media.exists() and not post.is_share:
        raise PostError("Le texte ne peut pas être vide.")
    post.text = text
    if not post.is_share:
        post.kind = kind if kind in Post.Kind.values else Post.Kind.NEWS
        links = resolve_link(user, link) if post.kind == Post.Kind.OFFER else {"product_id": None, "facility_id": None, "offer_id": None}
        for field, value in links.items():
            setattr(post, field, value)
    post.edited_at = timezone.now()
    post.save()
    return post


@transaction.atomic
def delete_post(post: Post, user) -> None:
    post = Post.objects.select_for_update().get(pk=post.pk)
    if post.author_id != user.pk and not user.is_staff:
        raise PostError("Tu ne peux pas supprimer cette publication.")
    if post.is_share and post.shared_from_id:
        Post.objects.filter(pk=post.shared_from_id, share_count__gt=0).update(share_count=F("share_count") - 1)
    _delete_files([item.file for item in post.media.all()])
    post.delete()


@transaction.atomic
def share_post(post: Post, user, text: str = "") -> Post:
    """Repartage : on partage toujours la publication d'origine."""
    original = post.shared_from if post.is_share else post
    if original is None or original.is_hidden or not original.author.is_active:
        raise PostError("Cette publication n'est plus disponible.")
    if original.author_id == user.pk:
        raise PostError("Tu ne peux pas repartager ta propre publication.")
    share = Post.objects.create(author=user, is_share=True, shared_from=original, text=text.strip())
    Post.objects.filter(pk=original.pk).update(share_count=F("share_count") + 1)
    return share


# --- J'aime ---------------------------------------------------------------------------------------------------


@transaction.atomic
def toggle_like(post: Post, user) -> tuple[bool, int]:
    deleted, _ = PostLike.objects.filter(post=post, user=user).delete()
    if deleted:
        Post.objects.filter(pk=post.pk).update(like_count=Greatest(F("like_count") - 1, 0))
    else:
        PostLike.objects.create(post=post, user=user)
        Post.objects.filter(pk=post.pk).update(like_count=F("like_count") + 1)
    return not deleted, Post.objects.values_list("like_count", flat=True).get(pk=post.pk)


@transaction.atomic
def toggle_comment_like(comment: Comment, user) -> tuple[bool, int]:
    deleted, _ = CommentLike.objects.filter(comment=comment, user=user).delete()
    if deleted:
        Comment.objects.filter(pk=comment.pk).update(like_count=Greatest(F("like_count") - 1, 0))
    else:
        CommentLike.objects.create(comment=comment, user=user)
        Comment.objects.filter(pk=comment.pk).update(like_count=F("like_count") + 1)
    return not deleted, Comment.objects.values_list("like_count", flat=True).get(pk=comment.pk)


# --- Commentaires (RG05) -------------------------------------------------------------------------------------


def comment_url(comment: Comment) -> str:
    return f"{comment.post.get_absolute_url()}#commentaire-{comment.pk}"


@transaction.atomic
def add_comment(*, post: Post, author, text: str, reply_to: Comment | None = None) -> Comment:
    text = text.strip()
    if not text:
        raise PostError("Ton commentaire est vide.")
    if post.is_hidden:
        raise PostError("Cette publication n'est plus disponible.")
    parent = None
    if reply_to is not None:
        if reply_to.post_id != post.pk or reply_to.is_hidden:
            raise PostError("Ce commentaire n'est plus disponible.")
        # Une réponse est rattachée au commentaire principal et garde le commentaire visé.
        parent = reply_to.parent or reply_to
    comment = Comment.objects.create(post=post, author=author, parent=parent, reply_to=reply_to, text=text[: Comment.TEXT_MAX])
    Post.objects.filter(pk=post.pk).update(comment_count=F("comment_count") + 1)
    if reply_to is not None and reply_to.author_id != author.pk:
        notify(
            reply_to.author,
            Notification.Kind.COMMENT_REPLY,
            f"@{author.username} t'a répondu",
            text[:200],
            url=comment_url(comment),
        )
    if post.author_id != author.pk and (reply_to is None or reply_to.author_id != post.author_id):
        notify(
            post.author,
            Notification.Kind.POST_COMMENT,
            f"@{author.username} a commenté ta publication",
            text[:200],
            url=comment_url(comment),
        )
    return comment


@transaction.atomic
def delete_comment(comment: Comment, user) -> int:
    """Auteur du commentaire, auteur de la publication ou équipe. Renvoie le nouveau total."""
    comment = Comment.objects.select_for_update().select_related("post").get(pk=comment.pk)
    if user.pk not in (comment.author_id, comment.post.author_id) and not user.is_staff:
        raise PostError("Tu ne peux pas supprimer ce commentaire.")
    removed = 1 + (comment.replies.count() if comment.parent_id is None else 0)
    post_id = comment.post_id
    comment.delete()
    Post.objects.filter(pk=post_id).update(comment_count=Greatest(F("comment_count") - removed, 0))
    return Post.objects.values_list("comment_count", flat=True).get(pk=post_id)


def comment_threads(post: Post, user) -> list[Comment]:
    """Commentaires principaux avec leurs réponses, et les j'aime du membre."""
    replies = Comment.objects.filter(is_hidden=False, author__is_active=True).select_related(
        "author", "author__profile", "reply_to", "reply_to__author"
    )
    roots = list(
        post.comments.filter(parent__isnull=True, is_hidden=False, author__is_active=True)
        .select_related("author", "author__profile")
        .prefetch_related(Prefetch("replies", queryset=replies, to_attr="visible_replies"))
    )
    everything = roots + [reply for root in roots for reply in root.visible_replies]
    liked = set()
    if user.is_authenticated and everything:
        liked = set(CommentLike.objects.filter(user=user, comment__in=everything).values_list("comment_id", flat=True))
    for comment in everything:
        comment.liked = comment.pk in liked
        comment.can_delete = user.is_authenticated and (
            user.pk in (comment.author_id, post.author_id) or user.is_staff
        )
    return roots


# --- Stories (5.3, RG04) ------------------------------------------------------------------------------------------


def active_stories():
    return Story.objects.filter(is_hidden=False, expires_at__gt=timezone.now(), author__is_active=True)


def _seen_ids(request, story_ids) -> set[int]:
    if request.user.is_authenticated:
        return set(StoryView.objects.filter(viewer=request.user, story_id__in=story_ids).values_list("story_id", flat=True))
    return set(request.session.get(SESSION_SEEN_KEY, [])) & set(story_ids)


def story_rail(request) -> list[dict]:
    """
    Bandeau : ma story (bouton +), puis mes abonnements avec des stories non vues,
    puis les autres membres. Un membre dont toutes les stories sont vues reste
    visible, en fin de bandeau, avec un anneau gris (« seen »).
    """
    user = request.user
    rows = list(active_stories().select_related("author", "author__profile").order_by("-created_at"))
    seen = _seen_ids(request, [s.pk for s in rows])
    authors: dict[int, dict] = {}
    for story in rows:
        entry = authors.setdefault(
            story.author_id, {"author": story.author, "latest": story.created_at, "count": 0, "unseen": 0, "is_me": False}
        )
        entry["count"] += 1
        if story.pk not in seen:
            entry["unseen"] += 1
    followed = set()
    if user.is_authenticated:
        followed = set(Follow.objects.filter(follower=user).values_list("following_id", flat=True))
    me = None
    if user.is_authenticated:
        me = authors.pop(user.pk, {"author": user, "latest": None, "count": 0, "unseen": 0})
        me["is_me"] = True
    others = list(authors.values())
    others.sort(key=lambda e: (not e["unseen"], e["author"].pk not in followed, -e["latest"].timestamp()))
    for entry in others:
        entry["followed"] = entry["author"].pk in followed
        entry["seen"] = not entry["unseen"]
    return ([me] if me else []) + others[:RAIL_LIMIT]


def stories_of(author, viewer, *, wall: bool = False):
    stories = Story.objects.filter(author=author, is_hidden=False)
    if not wall:
        stories = stories.filter(expires_at__gt=timezone.now())
    return list(stories.order_by("created_at"))


def mark_viewed(request, story: Story) -> None:
    if request.user.is_authenticated:
        if story.author_id != request.user.pk:
            StoryView.objects.get_or_create(story=story, viewer=request.user)
        return
    seen = set(request.session.get(SESSION_SEEN_KEY, []))
    seen.add(story.pk)
    request.session[SESSION_SEEN_KEY] = sorted(seen)[-500:]


@transaction.atomic
def react(story: Story, user, emoji: str) -> StoryReaction:
    if emoji not in STORY_REACTIONS:
        raise PostError("Réaction inconnue.")
    if story.author_id == user.pk:
        raise PostError("Tu ne peux pas réagir à ta propre story.")
    reaction, created = StoryReaction.objects.update_or_create(story=story, user=user, defaults={"emoji": emoji})
    StoryView.objects.get_or_create(story=story, viewer=user)
    if created:
        notify(
            story.author,
            Notification.Kind.STORY_REACTION,
            f"@{user.username} a réagi {emoji} à ta story",
            "",
            url=reverse("profiles:detail", args=[story.author.username]) + "#stories",
        )
    return reaction


def story_viewers(story: Story) -> list[dict]:
    reactions = dict(story.reactions.values_list("user_id", "emoji"))
    return [
        {"user": view.viewer, "at": view.viewed_at, "reaction": reactions.get(view.viewer_id, "")}
        for view in story.views.select_related("viewer", "viewer__profile").order_by("-viewed_at")
    ]


@transaction.atomic
def create_story(
    *, author, kind: str, upload=None, text: str = "", background: str = Story.Background.GREEN,
    duration: float | None = None, overlays=(),
) -> Story:
    """overlays : textes et emojis déjà contrôlés par StoryForm.clean_overlays."""
    story = Story(author=author, kind=kind, text=text.strip()[: Story.TEXT_MAX], background=background, overlays=list(overlays))
    if kind == Story.Kind.TEXT:
        if not story.text:
            raise PostError("Écris le texte de ta story.")
    elif upload is None:
        raise PostError("Ajoute une photo ou une vidéo.")
    if kind == Story.Kind.VIDEO:
        story.duration = min(float(duration or Story.MAX_VIDEO_SECONDS), Story.MAX_VIDEO_SECONDS)
    if upload is not None:
        story.media.save(upload.name, upload, save=False)
    story.save()
    return story


@transaction.atomic
def delete_story(story: Story, user) -> None:
    if story.author_id != user.pk and not user.is_staff:
        raise PostError("Tu ne peux pas supprimer cette story.")
    _delete_files([story.media])
    story.delete()
