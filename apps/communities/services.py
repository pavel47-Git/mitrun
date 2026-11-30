"""
Communautés (cahier des charges 8.1) :
- publique : on rejoint en un clic ; privée : demande validée par le créateur ou un modérateur ;
- rôles : créateur (un seul, ne peut pas quitter), modérateurs, membres ;
- le créateur nomme ou retire les modérateurs ; créateur et modérateurs acceptent
  les demandes et retirent des membres (un modérateur ne retire pas un autre modérateur) ;
- chaque communauté a son chat de groupe, ouvert à ses membres actifs.
"""

from django.db import transaction
from django.db.models import Count, Q
from django.urls import reverse

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Community, CommunityMembership

Role = CommunityMembership.Role
Status = CommunityMembership.Status


class CommunityError(Exception):
    pass


def visible_communities():
    return Community.objects.filter(is_active=True).annotate(
        member_count=Count("memberships", filter=Q(memberships__status=Status.ACTIVE), distinct=True)
    )


def membership_of(community: Community, user) -> CommunityMembership | None:
    if not user.is_authenticated:
        return None
    return CommunityMembership.objects.filter(community=community, user=user).first()


def _chat_join(community: Community, user) -> None:
    from apps.messaging.services import add_member

    add_member(community.conversation, user)


def _chat_leave(community: Community, user) -> None:
    from apps.messaging.services import remove_member

    remove_member(community.conversation, user)


@transaction.atomic
def create_community(*, creator, community: Community) -> Community:
    """Enregistre une communauté préparée (champs et photo), avec son créateur et son chat de groupe."""
    from apps.messaging.models import Conversation

    community.creator = creator
    community.save()
    CommunityMembership.objects.create(community=community, user=creator, role=Role.OWNER, status=Status.ACTIVE)
    Conversation.objects.create(kind=Conversation.Kind.COMMUNITY, community=community)
    _chat_join(community, creator)
    return community


def _managers(community: Community):
    return [m.user for m in community.memberships.filter(status=Status.ACTIVE, role__in=(Role.OWNER, Role.ADMIN)).select_related("user")]


@transaction.atomic
def join(community: Community, user) -> CommunityMembership:
    if not community.is_active:
        raise CommunityError("Cette communauté n'est plus active.")
    existing = CommunityMembership.objects.select_for_update().filter(community=community, user=user).first()
    if existing is not None:
        if existing.is_active:
            raise CommunityError("Tu fais déjà partie de cette communauté.")
        raise CommunityError("Ta demande est déjà envoyée : un modérateur va y répondre.")
    if community.is_private:
        membership = CommunityMembership.objects.create(community=community, user=user, status=Status.PENDING)
        for manager in _managers(community):
            notify(
                manager,
                Notification.Kind.COMMUNITY_REQUEST,
                f"Demande pour rejoindre {community.name}",
                f"@{user.username} souhaite rejoindre la communauté.",
                url=reverse("communities:manage", args=[community.slug]),
            )
        return membership
    membership = CommunityMembership.objects.create(community=community, user=user, status=Status.ACTIVE)
    _chat_join(community, user)
    return membership


def _manager_of(community: Community, user) -> CommunityMembership:
    membership = membership_of(community, user)
    if membership is None or not membership.can_manage:
        raise CommunityError("Seuls le créateur et les modérateurs peuvent faire cela.")
    return membership


@transaction.atomic
def approve(community: Community, manager, membership: CommunityMembership) -> CommunityMembership:
    _manager_of(community, manager)
    membership = CommunityMembership.objects.select_for_update().get(pk=membership.pk, community=community)
    if membership.is_active:
        return membership
    membership.status = Status.ACTIVE
    membership.save(update_fields=["status"])
    _chat_join(community, membership.user)
    notify(
        membership.user,
        Notification.Kind.COMMUNITY_ACCEPTED,
        f"Bienvenue dans {community.name} !",
        "Ta demande est acceptée : rejoins la discussion du groupe.",
        url=community.get_absolute_url(),
    )
    return membership


@transaction.atomic
def remove(community: Community, manager, membership: CommunityMembership) -> None:
    """Refuser une demande ou retirer un membre."""
    acting = _manager_of(community, manager)
    membership = CommunityMembership.objects.select_for_update().get(pk=membership.pk, community=community)
    if membership.role == Role.OWNER:
        raise CommunityError("Le créateur ne peut pas être retiré.")
    if membership.role == Role.ADMIN and acting.role != Role.OWNER:
        raise CommunityError("Seul le créateur peut retirer un modérateur.")
    was_active = membership.is_active
    membership.delete()
    if was_active:
        _chat_leave(community, membership.user)


@transaction.atomic
def set_role(community: Community, owner, membership: CommunityMembership, role: str) -> CommunityMembership:
    acting = membership_of(community, owner)
    if acting is None or acting.role != Role.OWNER:
        raise CommunityError("Seul le créateur nomme les modérateurs.")
    if role not in (Role.ADMIN, Role.MEMBER):
        raise CommunityError("Rôle inconnu.")
    membership = CommunityMembership.objects.select_for_update().get(pk=membership.pk, community=community)
    if membership.role == Role.OWNER or not membership.is_active:
        raise CommunityError("Ce rôle ne peut pas être modifié.")
    membership.role = role
    membership.save(update_fields=["role"])
    return membership


@transaction.atomic
def leave(community: Community, user) -> None:
    membership = membership_of(community, user)
    if membership is None:
        raise CommunityError("Tu ne fais pas partie de cette communauté.")
    if membership.role == Role.OWNER:
        raise CommunityError("Le créateur ne peut pas quitter sa communauté.")
    was_active = membership.is_active
    membership.delete()
    if was_active:
        _chat_leave(community, user)
