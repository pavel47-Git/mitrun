from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.decorators import member_required
from apps.core.audit import audit
from apps.core.constants import SPORTS
from apps.core.models import AuditLog

from . import services
from .forms import CommunityForm
from .models import Community, CommunityMembership
from .services import CommunityError

Role = CommunityMembership.Role
Status = CommunityMembership.Status


def community_list(request):
    communities = services.visible_communities().select_related("creator")
    query = (request.GET.get("q") or "").strip()[:80]
    sport = request.GET.get("sport") or ""
    if query:
        communities = communities.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if sport in dict(SPORTS):
        communities = communities.filter(sport=sport)
    page = Paginator(communities.order_by("-member_count", "-created_at"), 12).get_page(request.GET.get("page"))
    mine = set()
    if request.user.is_authenticated:
        # Identifiants de la page plutôt qu'une sous-requête limitée (refusée par MySQL).
        page_ids = [community.pk for community in page.object_list]
        mine = set(
            CommunityMembership.objects.filter(user=request.user, community__in=page_ids).values_list("community_id", "status")
        )
    for community in page.object_list:
        community.my_status = next((status for pk, status in mine if pk == community.pk), "")
    return render(
        request,
        "communities/list.html",
        {"page": page, "query": query, "sport": sport, "sports": SPORTS, "filtered": bool(query or sport)},
    )


@member_required
def my_communities(request):
    memberships = (
        CommunityMembership.objects.filter(user=request.user, community__is_active=True)
        .select_related("community")
        .order_by("status", "-created_at")
    )
    return render(request, "communities/mine.html", {"memberships": memberships})


def community_detail(request, slug):
    community = get_object_or_404(services.visible_communities().select_related("creator", "creator__profile"), slug=slug)
    membership = services.membership_of(community, request.user)
    members = (
        community.memberships.filter(status=Status.ACTIVE)
        .select_related("user", "user__profile")
        .order_by("role", "created_at")
    )
    return render(
        request,
        "communities/detail.html",
        {
            "community": community,
            "membership": membership,
            "members_preview": members[:12],
            "pending_count": community.memberships.filter(status=Status.PENDING).count() if membership and membership.can_manage else 0,
        },
    )


def _save(form, community: Community, *, creator=None) -> Community:
    """Applique le formulaire et les images ; une nouvelle communauté est créée avec son créateur et son chat."""
    for field in ("name", "sport", "visibility", "description"):
        setattr(community, field, form.cleaned_data[field])
    with transaction.atomic():
        obsolete = form.apply_images(community)
        if creator is not None:
            community = services.create_community(creator=creator, community=community)
        else:
            community.save()
        transaction.on_commit(lambda: [storage.delete(name) for storage, name in obsolete])
    return community


@member_required
@require_http_methods(["GET", "POST"])
def community_create(request):
    form = CommunityForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        community = _save(form, Community(), creator=request.user)
        audit(AuditLog.Action.CREATE, request=request, target=community, message="Communauté créée")
        messages.success(request, f"« {community.name} » est créée : invite tes partenaires d'entraînement !")
        return redirect(community.get_absolute_url())
    return render(request, "communities/form.html", {"form": form, "community": None})


def _managed(request, slug) -> tuple[Community, CommunityMembership]:
    community = get_object_or_404(Community, slug=slug, is_active=True)
    membership = services.membership_of(community, request.user)
    if membership is None or not membership.can_manage:
        raise Http404
    return community, membership


@member_required
@require_http_methods(["GET", "POST"])
def community_edit(request, slug):
    community, _ = _managed(request, slug)
    form = CommunityForm(request.POST or None, request.FILES or None, instance=community)
    if request.method == "POST" and form.is_valid():
        _save(form, community)
        audit(AuditLog.Action.UPDATE, request=request, target=community, message="Communauté modifiée")
        messages.success(request, "Communauté mise à jour.")
        return redirect(community.get_absolute_url())
    return render(request, "communities/form.html", {"form": form, "community": community})


@member_required
def community_manage(request, slug):
    community, acting = _managed(request, slug)
    memberships = community.memberships.select_related("user", "user__profile").order_by("status", "role", "created_at")
    return render(
        request,
        "communities/manage.html",
        {
            "community": community,
            "acting": acting,
            "pending": [m for m in memberships if m.status == Status.PENDING],
            "active": [m for m in memberships if m.status == Status.ACTIVE],
        },
    )


@member_required
@require_POST
def community_join(request, slug):
    community = get_object_or_404(Community, slug=slug, is_active=True)
    try:
        membership = services.join(community, request.user)
    except CommunityError as error:
        messages.info(request, str(error))
    else:
        if membership.is_active:
            messages.success(request, f"Bienvenue dans {community.name} ! La discussion du groupe t'est ouverte.")
        else:
            messages.success(request, "Demande envoyée : un modérateur va l'examiner.")
    return redirect(community.get_absolute_url())


@member_required
@require_POST
def community_leave(request, slug):
    community = get_object_or_404(Community, slug=slug, is_active=True)
    try:
        services.leave(community, request.user)
    except CommunityError as error:
        messages.error(request, str(error))
    else:
        messages.info(request, f"Tu as quitté {community.name}.")
    return redirect(community.get_absolute_url())


@member_required
@require_POST
def member_action(request, slug, pk, action):
    community = get_object_or_404(Community, slug=slug, is_active=True)
    membership = get_object_or_404(CommunityMembership.objects.select_related("user"), pk=pk, community=community)
    try:
        if action == "accepter":
            services.approve(community, request.user, membership)
            messages.success(request, f"@{membership.user.username} a rejoint la communauté.")
        elif action == "retirer":
            services.remove(community, request.user, membership)
            messages.info(request, f"@{membership.user.username} ne fait plus partie de la communauté.")
        elif action == "moderateur":
            services.set_role(community, request.user, membership, Role.ADMIN)
            messages.success(request, f"@{membership.user.username} est maintenant modérateur.")
        elif action == "membre":
            services.set_role(community, request.user, membership, Role.MEMBER)
            messages.info(request, f"@{membership.user.username} redevient membre.")
        else:
            raise Http404
    except CommunityError as error:
        messages.error(request, str(error))
    return redirect("communities:manage", slug=community.slug)


@member_required
def community_chat(request, slug):
    community = get_object_or_404(Community, slug=slug, is_active=True)
    membership = services.membership_of(community, request.user)
    if membership is None or not membership.is_active:
        messages.info(request, "Rejoins la communauté pour accéder à sa discussion.")
        return redirect(community.get_absolute_url())
    from apps.messaging.services import add_member

    add_member(community.conversation, request.user)
    return redirect(community.conversation.get_absolute_url())
