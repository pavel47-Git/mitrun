from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.audit import audit
from apps.core.http import is_ajax
from apps.core.models import AuditLog
from apps.core.navigation import optional_reverse
from apps.core.ratelimit import hit, identity_for, rate_limit
from apps.core.security import next_url_from_request
from apps.professional_profiles.models import ProfessionalApplication
from apps.professional_profiles.services import pro_profiles
from apps.profiles.services import follower_count, following_count

from . import athlete
from .decorators import member_required
from .forms import LoginForm, RegisterForm
from .referral import normalize_referral_code

REFERRAL_SESSION_KEY = "mitrun_ref"

# Tuiles de l'espace personnel : elles s'activent quand l'application existe.
DASHBOARD_TILES = (
    ("Mon profil", "user", "profiles:edit", "Photo, bannière, bio et ville"),
    ("Réservations", "calendar", "bookings:mine", "Terrains, salles et courts"),
    ("Abonnements", "bolt", "offers:my_subscriptions", "Forfaits et coaching"),
    ("Événements", "trophy", "events:mine", "Tes inscriptions"),
    ("Commandes", "cart", "marketplace:my_orders", "Suivi de tes achats"),
    ("Reçus", "shield", "finance:my_receipts", "Tous tes paiements"),
    ("Publications", "grid", "posts:mine", "Ce que tu as partagé"),
    ("Communautés", "users", "communities:mine", "Tes groupes"),
    ("Notifications", "bell", "notifications:list", "Ce qui s'est passé"),
    ("Parrainage", "heart", "finance:referral", "Filleuls et versements"),
)


def _default_redirect() -> str:
    return reverse(settings.LOGIN_REDIRECT_URL)


def _auth_response(request, panel_template, page_template, context, status=200):
    context["in_modal"] = is_ajax(request)
    template = panel_template if context["in_modal"] else page_template
    return render(request, template, context, status=status)


def _success(request, next_url):
    if is_ajax(request):
        return JsonResponse({"ok": True, "redirect": next_url})
    return redirect(next_url)


@sensitive_post_parameters("password")
@never_cache
@require_http_methods(["GET", "POST"])
@rate_limit("login")
def login_view(request):
    next_url = next_url_from_request(request, fallback=_default_redirect())
    if request.user.is_authenticated and request.method == "GET":
        return redirect(next_url)

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        auth_login(request, user)
        audit(AuditLog.Action.LOGIN, request=request, actor=user, target=user)
        messages.success(request, f"Content de vous revoir, {user.display_name} !")
        return _success(request, next_url)

    register_url = reverse("accounts:register")
    if next_url != _default_redirect():
        register_url += "?" + urlencode({"next": next_url})
    return _auth_response(
        request,
        "accounts/_login_panel.html",
        "accounts/login.html",
        {"form": form, "next": next_url, "register_url": register_url},
        status=400 if request.method == "POST" else 200,
    )


@sensitive_post_parameters("password")
@never_cache
@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect(_default_redirect())

    next_url = next_url_from_request(request, fallback=_default_redirect())
    ref = normalize_referral_code(request.GET.get("ref", ""))
    if ref:
        request.session[REFERRAL_SESSION_KEY] = ref
    ref = ref or request.session.get(REFERRAL_SESSION_KEY, "")

    form = RegisterForm(request.POST or None, initial={"referral_code": ref})
    if request.method == "POST" and form.is_valid():
        if not hit("register", identity_for(request)):
            form.add_error(None, "Trop d'inscriptions depuis cette connexion. Réessayez dans une heure.")
        else:
            user = form.save()
            audit(
                AuditLog.Action.REGISTER,
                request=request,
                actor=user,
                target=user,
                sponsor=user.referred_by.username if user.referred_by else "",
                terms_version=user.terms_version,
            )
            auth_login(request, user)
            request.session.pop(REFERRAL_SESSION_KEY, None)
            messages.success(request, f"Bienvenue sur MITRUN, {user.username} ! Ton compte est prêt.")
            return _success(request, next_url)

    login_url = reverse("accounts:login")
    if next_url != _default_redirect():
        login_url += "?" + urlencode({"next": next_url})
    return _auth_response(
        request,
        "accounts/_register_panel.html",
        "accounts/register.html",
        {
            "form": form,
            "next": next_url,
            "login_url": login_url,
            "terms_url": optional_reverse("core:terms"),
        },
        status=400 if request.method == "POST" else 200,
    )


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        audit(AuditLog.Action.LOGOUT, request=request, target=request.user)
        auth_logout(request)
        messages.info(request, "Vous êtes déconnecté. À bientôt sur MITRUN !")
    return redirect(settings.LOGOUT_REDIRECT_URL)


@member_required
def dashboard(request):
    user = request.user
    tiles = [
        {"label": label, "icon": icon, "url": optional_reverse(route), "text": text}
        for label, icon, route, text in DASHBOARD_TILES
    ]
    invite_url = request.build_absolute_uri(reverse("accounts:register")) + "?" + urlencode({"ref": user.referral_code})
    return render(
        request,
        "accounts/dashboard.html",
        {
            "tiles": tiles,
            "invite_url": invite_url,
            "pro_profiles": pro_profiles(user),
            "pro_applications": ProfessionalApplication.objects.filter(user=user).exclude(
                status=ProfessionalApplication.Status.APPROVED
            )[:4],
            "stats": {
                "followers": follower_count(user),
                "following": following_count(user),
                "referrals": user.referrals.count(),
            },
            **personal_overview(user),
            **athlete.overview(user),
        },
    )


def personal_overview(user) -> dict:
    """Compteurs et prochains rendez-vous de l'espace personnel (cahier des charges 11.1)."""
    from django.db.models import Q
    from django.utils import timezone

    from apps.finance.options import is_boosted, is_verified

    now = timezone.now()
    agenda = []
    counts = {"bookings": 0, "subscriptions": 0, "events": 0}
    try:
        from apps.bookings.models import Booking

        bookings = Booking.objects.filter(client=user, start_at__gt=now).filter(
            Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.PENDING, paid_at__isnull=False)
        ).select_related("facility")
        counts["bookings"] = bookings.count()
        agenda += [
            {"kind": "Réservation", "icon": "calendar", "title": b.facility.name, "where": b.facility.city, "at": b.start_at,
             "status": b.get_status_display(), "url": b.facility.get_absolute_url()}
            for b in bookings.order_by("start_at")[:3]
        ]
    except ImportError:
        pass
    try:
        from apps.offers.models import OfferPurchase

        counts["subscriptions"] = OfferPurchase.objects.filter(member=user, status=OfferPurchase.Status.ACTIVE, ends_at__gt=now).count()
    except ImportError:
        pass
    try:
        from apps.events.models import EventRegistration, SportEvent

        registrations = EventRegistration.objects.filter(
            member=user, status=EventRegistration.Status.CONFIRMED,
            event__status=SportEvent.Status.PUBLISHED, event__starts_at__gt=now,
        ).select_related("event")
        counts["events"] = registrations.count()
        agenda += [
            {"kind": "Événement", "icon": "trophy", "title": r.event.title, "where": r.event.city, "at": r.event.starts_at,
             "status": "Inscrit", "url": r.event.get_absolute_url()}
            for r in registrations.order_by("event__starts_at")[:3]
        ]
    except ImportError:
        pass
    agenda.sort(key=lambda item: item["at"])
    return {"counts": counts, "agenda": agenda[:4], "badge_verified": is_verified(user), "badge_boosted": is_boosted(user)}
