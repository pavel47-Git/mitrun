"""
Recherche globale (cahier des charges 9.4) : une seule saisie cherche dans les coachs,
espaces, produits, forfaits, communautés, événements, membres et publications.

Plusieurs mots possibles : chaque mot doit apparaître (dans l'un des champs de
l'objet), quel que soit l'ordre. « foot douala » trouve un espace de football à Douala.
"""

import re
from dataclasses import dataclass, field
from functools import reduce
from operator import and_, or_

from django.contrib.auth import get_user_model
from django.db.models import Count, Q

from .constants import SPORTS

MAX_WORDS = 6
MIN_LENGTH = 2


@dataclass
class Section:
    key: str
    title: str
    icon: str
    template: str
    grid: str
    items: list = field(default_factory=list)
    total: int = 0
    more_url: str = ""


def words_of(query: str) -> list[str]:
    words = [w for w in re.split(r"\s+", query.strip()) if len(w) >= MIN_LENGTH]
    return words[:MAX_WORDS]


def _labels(choices, word: str) -> list[str]:
    """Codes dont le libellé contient le mot (« foot » → football)."""
    word = word.lower()
    return [code for code, label in choices if word in str(label).lower() or word in str(code).lower()]


def _match(words: list[str], fields: list[str], choice_fields: dict | None = None, choice_lists: dict | None = None) -> Q:
    """
    Chaque mot doit être trouvé dans au moins un des champs. `choice_lists` : champs JSON
    contenant une liste de codes (ex. les disciplines d'un coach).
    """
    per_word = []
    for word in words:
        options = [Q(**{f"{name}__icontains": word}) for name in fields]
        for name, choices in (choice_fields or {}).items():
            codes = _labels(choices, word)
            if codes:
                options.append(Q(**{f"{name}__in": codes}))
        for name, choices in (choice_lists or {}).items():
            options.extend(Q(**{f"{name}__icontains": f'"{code}"'}) for code in _labels(choices, word))
        per_word.append(reduce(or_, options))
    return reduce(and_, per_word)


def _take(section: Section, queryset, limit: int) -> Section:
    rows = list(queryset[: limit + 1])
    section.items = rows[:limit]
    section.total = len(rows) if len(rows) <= limit else queryset.count()
    return section


def search(query: str, user) -> list[Section]:
    from apps.communities.services import visible_communities
    from apps.events.services import upcoming_events
    from apps.facilities.models import Facility
    from apps.marketplace.models import Category
    from apps.marketplace.services import visible_products
    from apps.offers.services import visible_offers
    from apps.posts.services import decorate, visible_posts, with_relations
    from apps.professional_profiles.models import CoachProfile
    from apps.profiles.services import decorate_coaches

    from .navigation import optional_reverse

    words = words_of(query)
    if not words:
        return []
    encoded = "+".join(words)
    sections = []

    coaches = decorate_coaches(
        CoachProfile.objects.filter(is_active=True, user__is_active=True)
        .select_related("user", "user__profile")
        .filter(
            _match(
                words,
                ["user__username", "user__profile__display_name", "description", "city", "zone"],
                {"discipline": SPORTS},
                {"disciplines": SPORTS},
            )
        )
    ).order_by("-is_boosted", "-is_verified", "-validated_at")
    sections.append(_take(Section("coachs", "Coachs", "stopwatch", "profiles/_coach_card.html", "coach-grid",
                                  more_url=f"{optional_reverse('profiles:coach_list')}?q={encoded}"), coaches, 6))

    facilities = (
        Facility.objects.filter(status=Facility.Status.PUBLISHED, manager__is_active=True)
        .select_related("manager")
        .filter(_match(words, ["name", "description", "address", "city", "equipment"], {"kind": Facility.Kind.choices}))
        .order_by("-created_at")
    )
    sections.append(_take(Section("espaces", "Espaces", "pitch", "facilities/_facility_card.html", "facility-grid",
                                  more_url=f"{optional_reverse('facilities:list')}?q={encoded}"), facilities, 6))

    categories = list(Category.objects.values_list("pk", "name"))
    products = visible_products().filter(
        _match(words, ["name", "description", "category_other", "shop__name", "shop__city"], {"category_id": categories})
    ).order_by("-is_boosted", "-created_at")
    sections.append(_take(Section("produits", "Produits", "store", "marketplace/_product_card.html", "product-grid",
                                  more_url=f"{optional_reverse('marketplace:product_list')}?q={encoded}"), products, 8))

    offers = visible_offers().filter(
        _match(words, ["title", "description", "owner__username", "owner__profile__display_name", "facility__name", "facility__city"])
    ).order_by("-is_boosted", "price")
    sections.append(_take(Section("forfaits", "Forfaits et abonnements", "bolt", "offers/_offer_card.html", "facility-grid",
                                  more_url=optional_reverse("offers:list") or ""), offers, 6))

    communities = visible_communities().filter(_match(words, ["name", "description"], {"sport": SPORTS})).order_by("-member_count")
    sections.append(_take(Section("communautes", "Communautés", "users", "communities/_community_card.html", "community-grid",
                                  more_url=f"{optional_reverse('communities:list')}?q={encoded}"), communities, 6))

    events = upcoming_events().filter(_match(words, ["title", "description", "venue", "city"], {"sport": SPORTS}))
    sections.append(_take(Section("evenements", "Événements", "trophy", "events/_event_card.html", "event-grid",
                                  more_url=f"{optional_reverse('events:list')}?q={encoded}"), events, 6))

    members = (
        get_user_model().objects.filter(is_active=True)
        .select_related("profile")
        .filter(_match(words, ["username", "profile__display_name", "profile__city", "profile__bio"]))
        .annotate(followers=Count("follower_links"))
        .order_by("-followers", "-date_joined")
    )
    sections.append(_take(Section("membres", "Membres", "user", "core/_search_member.html", "member-grid",
                                  more_url=f"{optional_reverse('profiles:members')}?q={encoded}"), members, 8))

    posts = with_relations(visible_posts().filter(_match(words, ["text", "author__username", "author__profile__display_name"]))).order_by("-created_at")
    section = _take(Section("publications", "Publications", "grid", "posts/_post_card.html", "search-posts"), posts, 4)
    section.items = decorate(section.items, user)
    sections.append(section)

    # Les cartes de communauté affichent l'état d'adhésion du membre.
    found = next(s for s in sections if s.key == "communautes").items
    statuses = {}
    if user.is_authenticated and found:
        from apps.communities.models import CommunityMembership

        statuses = dict(
            CommunityMembership.objects.filter(user=user, community__in=found).values_list("community_id", "status")
        )
    for community in found:
        community.my_status = statuses.get(community.pk, "")
    return sections
