from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.accounts.decorators import member_required
from apps.core.security import next_url_from_request
from apps.facilities.forms import BookingForm
from apps.facilities.models import Facility
from apps.payments.services import checkout_url
from apps.professional_profiles.decorators import pro_required

from . import services
from .models import Booking

UPCOMING = (Booking.Status.PENDING, Booking.Status.CONFIRMED)


@require_POST
@member_required
def book(request, pk):
    facility = get_object_or_404(Facility, pk=pk, status=Facility.Status.PUBLISHED)
    form = BookingForm(request.POST)
    if not form.is_valid():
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
        )
    except services.BookingError as error:
        messages.error(request, str(error))
        return redirect(facility.get_absolute_url() + "#reserver")
    return redirect(checkout_url(booking.payment))


def _refresh_states():
    services.release_expired_holds()
    services.complete_past_bookings()


@member_required
def my_bookings(request):
    _refresh_states()
    bookings = Booking.objects.filter(client=request.user).select_related("facility", "payment", "payment__receipt")
    tab = request.GET.get("vue", "a-venir")
    if tab == "historique":
        bookings = bookings.exclude(status__in=UPCOMING).order_by("-start_at")
    else:
        bookings = bookings.filter(status__in=UPCOMING).order_by("start_at")
    page = Paginator(bookings, 15).get_page(request.GET.get("page"))
    return render(request, "bookings/mine.html", {"page": page, "tab": tab})


@pro_required("facility_manager")
def received(request):
    _refresh_states()
    bookings = Booking.objects.filter(facility__manager=request.user).exclude(
        status=Booking.Status.PENDING, paid_at__isnull=True
    ).select_related("facility", "client", "client__profile", "payment")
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
