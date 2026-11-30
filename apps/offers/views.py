from functools import wraps

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.decorators import member_required
from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.finance.options import is_verified
from apps.payments.services import checkout_url

from . import services
from .services import visible_offers
from .forms import KINDS_BY_ACTIVITY, OfferForm, offer_activities
from .models import Offer, OfferPurchase


def offers_pro_required(view_func):
    """Réservé aux coachs et gestionnaires d'espace validés."""

    @wraps(view_func)
    @member_required
    def wrapped(request, *args, **kwargs):
        if not offer_activities(request.user):
            messages.info(request, "Les offres sont réservées aux coachs et aux gestionnaires d'espace validés.")
            return redirect("pro:apply")
        return view_func(request, *args, **kwargs)

    return wrapped




def offer_list(request):
    offers = visible_offers()
    audience = request.GET.get("pour", "")
    kind = request.GET.get("type", "")
    if audience == "coach":
        offers = offers.filter(activity=Offer.Activity.COACH)
    elif audience == "espace":
        offers = offers.filter(activity=Offer.Activity.FACILITY_MANAGER)
    if kind in Offer.Kind.values:
        offers = offers.filter(kind=kind)
    offers = offers.order_by("-is_boosted", "-created_at")
    page = Paginator(offers, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "offers/list.html",
        {"page": page, "audience": audience, "kind": kind, "kinds": Offer.Kind.choices, "filtered": bool(audience or kind)},
    )


def offer_detail(request, pk):
    offer = get_object_or_404(Offer.objects.select_related("owner", "owner__profile", "facility"), pk=pk)
    is_owner = request.user.is_authenticated and request.user.pk == offer.owner_id
    visible = visible_offers().filter(pk=offer.pk).exists()
    if not visible and not (is_owner or request.user.is_staff):
        raise Http404
    current = None
    if request.user.is_authenticated and not is_owner:
        services.expire_subscriptions()
        current = OfferPurchase.objects.filter(
            offer=offer, member=request.user, status=OfferPurchase.Status.ACTIVE, ends_at__gt=timezone.now()
        ).order_by("-ends_at").first()
    return render(
        request,
        "offers/detail.html",
        {
            "offer": offer,
            "is_owner": is_owner,
            "is_available": visible,
            "current": current,
            "owner_verified": is_verified(offer.owner),
            "subscribers": services.active_subscribers_count(offer) if is_owner else None,
        },
    )


@require_POST
@member_required
def subscribe(request, pk):
    offer = get_object_or_404(Offer, pk=pk)
    if not visible_offers().filter(pk=offer.pk).exists():
        messages.error(request, "Cette offre n'est plus proposée.")
        return redirect("offers:list")
    try:
        purchase = services.start_subscription(offer, request.user)
    except services.OfferError as error:
        messages.error(request, str(error))
        return redirect(offer.get_absolute_url())
    return redirect(checkout_url(purchase.payment))


@member_required
def my_subscriptions(request):
    services.expire_subscriptions()
    purchases = (
        OfferPurchase.objects.filter(member=request.user)
        .exclude(status__in=[OfferPurchase.Status.PENDING, OfferPurchase.Status.CANCELLED])
        .select_related("offer", "offer__owner", "offer__owner__profile", "payment", "payment__receipt")
    )
    now = timezone.now()
    active = [purchase for purchase in purchases if purchase.status == OfferPurchase.Status.ACTIVE and purchase.ends_at > now]
    past = [purchase for purchase in purchases if purchase not in active]
    return render(request, "offers/my_subscriptions.html", {"active": active, "past": past})


@offers_pro_required
def my_offers(request):
    services.expire_subscriptions()
    offers = services.annotate_subscribers(Offer.objects.filter(owner=request.user).select_related("facility"))
    received = (
        OfferPurchase.objects.filter(offer__owner=request.user)
        .exclude(status__in=[OfferPurchase.Status.PENDING, OfferPurchase.Status.CANCELLED])
        .select_related("offer", "member", "member__profile")
        .order_by("-activated_at", "-created_at")
    )
    page = Paginator(received, 20).get_page(request.GET.get("page"))
    return render(request, "offers/mine.html", {"offers": offers, "page": page})


@offers_pro_required
@require_http_methods(["GET", "POST"])
def offer_create(request):
    form = OfferForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        offer = form.save()
        audit(AuditLog.Action.CREATE, request=request, target=offer, message="Offre créée")
        messages.success(request, "Offre publiée : elle est proposée dès maintenant.")
        return redirect("offers:mine")
    return render(request, "offers/form.html", {"form": form, "offer": None, "kinds_by_activity": KINDS_BY_ACTIVITY})


@offers_pro_required
@require_http_methods(["GET", "POST"])
def offer_edit(request, pk):
    offer = get_object_or_404(Offer, pk=pk, owner=request.user)
    form = OfferForm(request.POST or None, request.FILES or None, instance=offer, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        audit(AuditLog.Action.UPDATE, request=request, target=offer, message="Offre modifiée")
        messages.success(request, "Offre mise à jour. Les souscriptions déjà payées ne changent pas.")
        return redirect("offers:mine")
    return render(request, "offers/form.html", {"form": form, "offer": offer, "kinds_by_activity": KINDS_BY_ACTIVITY})


@require_POST
@offers_pro_required
def offer_toggle(request, pk):
    offer = get_object_or_404(Offer, pk=pk, owner=request.user)
    offer = services.toggle_offer(offer, request.user)
    messages.success(request, "Offre proposée." if offer.is_active else "Offre retirée : elle n'est plus visible.")
    return redirect("offers:mine")


@require_POST
@offers_pro_required
def use_session(request, pk):
    purchase = get_object_or_404(OfferPurchase, pk=pk, offer__owner=request.user)
    try:
        purchase = services.use_session(purchase, request.user)
    except services.OfferError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Séance décomptée pour @{purchase.member.username} : {purchase.sessions_remaining} restante(s).")
    return redirect("offers:mine")
