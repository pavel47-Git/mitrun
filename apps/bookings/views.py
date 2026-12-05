from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.accounts.decorators import member_required
from apps.core.qrcode import qr_svg
from apps.core.ratelimit import rate_limit
from apps.core.security import next_url_from_request
from apps.facilities.forms import BookingForm
from apps.facilities.models import Facility
from apps.payments.models import Payment
from apps.payments.services import checkout_url
from apps.professional_profiles.decorators import pro_required

from . import services, team
from .models import Booking, TeamCollection

UPCOMING = (Booking.Status.PENDING, Booking.Status.CONFIRMED)


@require_POST
@member_required
def book(request, pk):
    facility = get_object_or_404(Facility, pk=pk, status=Facility.Status.PUBLISHED)
    form = BookingForm(request.POST)
    if not form.is_valid():
        if "participants" in form.errors:
            messages.error(request, form.errors["participants"][0])
        else:
            messages.error(request, "Choisis un jour, une heure et une durée.")
        return redirect(facility.get_absolute_url() + "#reserver")
    try:
        booking = services.create_booking(
            facility,
            request.user,
            form.cleaned_data["date"],
            form.cleaned_data["start_hour"],
            form.cleaned_data["hours"],
            form.cleaned_data["note"],
            team=form.team,
        )
    except services.BookingError as error:
        messages.error(request, str(error))
        return redirect(facility.get_absolute_url() + "#reserver")
    if form.team:
        messages.success(request, "Cotisation lancée ! Partage le lien à ton équipe : chacun paie sa part.")
        return redirect(booking.collection.get_absolute_url())
    return redirect(checkout_url(booking.payment))


def _refresh_states():
    services.release_expired_holds()
    services.complete_past_bookings()


@member_required
def my_bookings(request):
    _refresh_states()
    bookings = Booking.objects.filter(client=request.user).select_related("facility", "payment", "payment__receipt", "collection")
    tab = request.GET.get("vue", "a-venir")
    if tab == "historique":
        bookings = bookings.exclude(status__in=UPCOMING).order_by("-start_at")
    else:
        bookings = bookings.filter(status__in=UPCOMING).order_by("start_at")
    page = Paginator(bookings, 15).get_page(request.GET.get("page"))
    # Cotisations d'autres capitaines auxquelles le membre a payé une part.
    joined = (
        TeamCollection.objects.filter(
            pk__in=Payment.objects.filter(
                payer=request.user, purpose=Payment.Purpose.TEAM, status=Payment.Status.SUCCEEDED
            ).values("object_id"),
            booking__end_at__gt=timezone.now(),
        )
        .exclude(captain=request.user)
        .select_related("booking__facility", "captain")
    )
    return render(request, "bookings/mine.html", {"page": page, "tab": tab, "joined": joined})


@pro_required("facility_manager")
def received(request):
    _refresh_states()
    bookings = Booking.objects.filter(facility__manager=request.user).exclude(
        status=Booking.Status.PENDING, paid_at__isnull=True
    ).select_related("facility", "client", "client__profile", "payment", "collection")
    tab = request.GET.get("vue", "a-traiter")
    if tab == "a-venir":
        bookings = bookings.filter(status=Booking.Status.CONFIRMED).order_by("start_at")
    elif tab == "historique":
        bookings = bookings.exclude(status__in=UPCOMING).order_by("-start_at")
    else:
        tab = "a-traiter"
        bookings = bookings.filter(status=Booking.Status.PENDING).order_by("start_at")
    counts = {
        "pending": Booking.objects.filter(facility__manager=request.user, status=Booking.Status.PENDING, paid_at__isnull=False).count(),
        "upcoming": Booking.objects.filter(facility__manager=request.user, status=Booking.Status.CONFIRMED).count(),
    }
    page = Paginator(bookings, 15).get_page(request.GET.get("page"))
    return render(request, "bookings/received.html", {"page": page, "tab": tab, "counts": counts})


@require_POST
@member_required
def client_cancel(request, pk):
    booking = get_object_or_404(Booking, pk=pk, client=request.user)
    try:
        services.cancel_by_client(booking, request.user, request.POST.get("reason", ""))
    except services.BookingError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Réservation annulée. Si tu avais payé, tu es remboursé automatiquement.")
    return redirect("bookings:mine")


@require_POST
@pro_required("facility_manager")
def manager_action(request, pk):
    booking = get_object_or_404(Booking, pk=pk, facility__manager=request.user)
    action = request.POST.get("action")
    message = request.POST.get("message", "")
    try:
        if action == "confirm":
            services.confirm_booking(booking, request.user, message)
            messages.success(request, "Réservation confirmée. Le client est prévenu.")
        elif action == "refuse":
            services.refuse_booking(booking, request.user, message)
            messages.info(request, "Réservation refusée. Le client est remboursé et prévenu.")
        elif action == "cancel":
            services.cancel_by_manager(booking, request.user, message)
            messages.info(request, "Réservation annulée. Le client est remboursé et prévenu.")
        else:
            messages.error(request, "Action inconnue.")
    except services.BookingError as error:
        messages.error(request, str(error))
    return redirect(next_url_from_request(request, fallback=reverse("bookings:received")))


# --- Cotisation d'équipe ----------------------------------------------------------------------------


def _collection(token) -> TeamCollection:
    return get_object_or_404(
        TeamCollection.objects.select_related("booking__facility", "booking__facility__manager", "captain", "captain__profile"),
        token=token,
    )


@never_cache
def collection(request, token):
    """Page de la cotisation, ouverte par le lien d'invitation (jeton secret)."""
    item = _collection(token)
    if item.status == TeamCollection.Status.OPEN and item.deadline <= timezone.now():
        team.expire_due()
        item.refresh_from_db()
    user = request.user if request.user.is_authenticated else None
    figures = team.state(item, user=user)
    invite_url = request.build_absolute_uri(item.get_absolute_url())
    is_captain = user is not None and user.pk == item.captain_id
    share_text = (
        f"Cotisation MITRUN : {item.booking.facility.name}, {timezone.localtime(item.booking.start_at):%d/%m à %H h}. "
        f"Ta part : {figures['next_share']:.0f} XAF. Paie ici : {invite_url}"
    )
    return render(
        request,
        "bookings/collection.html",
        {
            "item": item,
            "booking": item.booking,
            "figures": figures,
            "is_captain": is_captain,
            "is_manager": user is not None and user.pk == item.booking.facility.manager_id,
            "invite_url": invite_url,
            "share_text": share_text,
            "qr": mark_safe(qr_svg(invite_url, ecc="M", title="QR code du lien de la cotisation")) if is_captain and item.is_open else "",
            "deadline_iso": item.deadline.isoformat(),
        },
    )


@require_POST
@member_required
@rate_limit("payments", by="user")
def collection_pay(request, token):
    item = _collection(token)
    try:
        payment = team.contribute(item, request.user, cover_rest=request.POST.get("part") == "reste")
    except team.TeamError as error:
        messages.error(request, str(error))
        return redirect(item.get_absolute_url())
    return redirect(checkout_url(payment))


@require_POST
@member_required
def collection_cancel(request, token):
    item = _collection(token)
    try:
        refunded = team.cancel(item, request.user)
    except team.TeamError as error:
        messages.error(request, str(error))
    else:
        messages.info(request, "Cotisation annulée : le créneau est libéré" + (f" et {refunded} participant(s) remboursé(s)." if refunded else "."))
    return redirect(item.get_absolute_url())

