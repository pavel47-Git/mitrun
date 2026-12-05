from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.decorators import member_required
from apps.core.audit import audit
from apps.core.http import is_ajax, json_error
from apps.core.models import AuditLog
from apps.core.constants import SPORTS
from apps.core.navigation import optional_reverse
from apps.finance.models import ProClick
from apps.finance.options import is_boosted, is_verified
from apps.finance.visits import record_visit
from apps.professional_profiles.models import CoachProfile, discipline_q
from apps.professional_profiles.services import pro_profiles
from apps.offers.services import visible_offers
from apps.reviews import services as reviews
from apps.reviews.models import Review

from .forms import ProfileForm
from .models import Follow, Profile
from .services import FollowError, decorate_coaches, follower_count, is_following, profile_stats, toggle_follow

User = get_user_model()


def _get_member(username):
    return get_object_or_404(
        User.objects.select_related("profile"), username__iexact=username, is_active=True
    )


def profile_detail(request, username):
    member = _get_member(username)
    Profile.objects.get_or_create(user=member)
    coach = CoachProfile.objects.filter(user=member, is_active=True).first()
    is_owner = request.user.is_authenticated and request.user.pk == member.pk
    coach_context = {}
    if coach is not None:
        # Chaque visite unique d'un profil de coach est comptée (démarrage offert, RG12).
        record_visit(request, ProClick.Kind.COACH, member.pk, member)
        own_review = None
        if request.user.is_authenticated:
            own_review = Review.objects.filter(
                author=request.user, target_type=Review.Target.COACH, target_id=member.pk
            ).first()
        coach_context = {
            "coach": coach,
            "review_summary": reviews.summary(Review.Target.COACH, member.pk),
            "reviews": reviews.recent(Review.Target.COACH, member.pk),
            "own_review": own_review,
            "review_target": Review.Target.COACH,
            "review_target_id": member.pk,
            "can_review": request.user.is_authenticated and not is_owner,
            "contact_url": optional_reverse("messaging:start", member.username),
            "pro_offers": visible_offers().filter(owner=member, activity="coach").order_by("price"),
        }
    from apps.posts.models import Story
    from apps.posts.services import profile_page
    from apps.posts.views import PROFILE_TABS

    profile_tab = request.GET.get("onglet") or "publications"
    if profile_tab not in dict(PROFILE_TABS):
        profile_tab = "publications"
    tab_page = profile_page(request.user, member, profile_tab, 1)
    tab_next_url = (
        reverse("posts:profile_tab", args=[member.username, profile_tab]) + "?page=2" if tab_page["next_page"] else ""
    )
    followers_preview = (
        User.objects.filter(following_links__following=member, is_active=True)
        .select_related("profile")
        .order_by("-following_links__created_at")[:6]
    )
    return render(
        request,
        "profiles/detail.html",
        {
            "member": member,
            "is_owner": is_owner,
            "is_following": is_following(request.user, member),
            "stats": profile_stats(member),
            "followers_preview": followers_preview,
            "pro_profiles": pro_profiles(member),
            "is_verified": is_verified(member),
            "is_boosted": is_boosted(member),
            "profile_tab": profile_tab,
            "profile_tabs": PROFILE_TABS,
            "tab_page": tab_page,
            "tab_next_url": tab_next_url,
            "has_stories": Story.objects.filter(author=member, is_hidden=False).exists(),
            **coach_context,
        },
    )


def member_list(request):
    """Annuaire des membres : recherche par nom, pseudo ou ville."""
    from django.db.models import Exists, OuterRef
    from django.utils import timezone

    from apps.finance.models import VerificationRequest

    now = timezone.now()
    members = (
        User.objects.filter(is_active=True)
        .select_related("profile")
        .annotate(
            # distinct=True : les deux comptes ne se multiplient pas entre eux.
            followers=Count("follower_links", distinct=True),
            post_count=Count("posts", filter=Q(posts__is_hidden=False), distinct=True),
            is_verified=Exists(
                VerificationRequest.objects.filter(
                    user=OuterRef("pk"), status=VerificationRequest.Status.APPROVED, starts_at__lte=now, ends_at__gt=now
                )
            ),
        )
    )
    query = (request.GET.get("q") or "").strip()[:80]
    if query:
        members = members.filter(
            Q(username__icontains=query) | Q(profile__display_name__icontains=query) | Q(profile__city__icontains=query)
        )
    page = Paginator(members.order_by("-followers", "-date_joined"), 24).get_page(request.GET.get("page"))
    following = set()
    if request.user.is_authenticated:
        # Identifiants de la page plutôt qu'une sous-requête limitée (refusée par MySQL).
        page_ids = [member.pk for member in page.object_list]
        following = set(Follow.objects.filter(follower=request.user, following__in=page_ids).values_list("following_id", flat=True))
    for member in page.object_list:
        member.is_followed = member.pk in following
    return render(request, "profiles/member_list.html", {"page": page, "query": query})


def coach_list(request):
    """Annuaire des coachs validés : recherche par discipline, ville ou nom (6.1)."""
    coaches = CoachProfile.objects.filter(is_active=True, user__is_active=True).select_related("user", "user__profile")
    query = (request.GET.get("q") or "").strip()
    discipline = request.GET.get("discipline") or ""
    city = (request.GET.get("ville") or "").strip()
    if query:
        coaches = coaches.filter(
            Q(user__username__icontains=query) | Q(user__profile__display_name__icontains=query) | Q(description__icontains=query)
        )
    if discipline in dict(SPORTS):
        coaches = coaches.filter(discipline_q(discipline))
    if city:
        coaches = coaches.filter(Q(city__icontains=city) | Q(zone__icontains=city))
    coaches = decorate_coaches(coaches).order_by("-is_boosted", "-is_verified", "-validated_at")
    page = Paginator(coaches, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "profiles/coach_list.html",
        {
            "page": page,
            "query": query,
            "discipline": discipline,
            "city": city,
            "sports": SPORTS,
            "filtered": bool(query or discipline or city),
        },
    )


@member_required
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            audit(AuditLog.Action.UPDATE, request=request, target=profile, message="Profil modifié")
            messages.success(request, "Ton profil est à jour.")
            return redirect("profiles:detail", username=request.user.username)
        messages.error(request, "Certains champs sont à corriger.")
    return render(request, "profiles/edit.html", {"form": form, "profile": profile})


@require_POST
@member_required
def follow_toggle(request, username):
    member = _get_member(username)
    try:
        following = toggle_follow(request.user, member)
    except FollowError as error:
        if is_ajax(request):
            return json_error(str(error), status=400)
        messages.error(request, str(error))
        return redirect("profiles:detail", username=member.username)

    count = follower_count(member)
    if is_ajax(request):
        return JsonResponse({"ok": True, "following": following, "followers": count})
    if following:
        messages.success(request, f"Tu es maintenant abonné à {member.display_name}.")
    else:
        messages.info(request, f"Tu n'es plus abonné à {member.display_name}.")
    return redirect("profiles:detail", username=member.username)


def _follow_list(request, username, mode):
    member = _get_member(username)
    if mode == "followers":
        queryset = User.objects.filter(following_links__following=member, is_active=True).order_by(
            "-following_links__created_at"
        )
        title = "Abonnés"
    else:
        queryset = User.objects.filter(follower_links__follower=member, is_active=True).order_by(
            "-follower_links__created_at"
        )
        title = "Abonnements"
    page = Paginator(queryset.select_related("profile"), 24).get_page(request.GET.get("page"))
    followed_ids = set()
    if request.user.is_authenticated:
        # Identifiants de la page plutôt qu'une sous-requête limitée (refusée par MySQL).
        page_ids = [member.pk for member in page.object_list]
        followed_ids = set(
            Follow.objects.filter(follower=request.user, following__in=page_ids).values_list(
                "following_id", flat=True
            )
        )
    return render(
        request,
        "profiles/follow_list.html",
        {"member": member, "page": page, "title": title, "mode": mode, "followed_ids": followed_ids},
    )


def followers_list(request, username):
    return _follow_list(request, username, "followers")


def following_list(request, username):
    return _follow_list(request, username, "following")
