from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.decorators import member_required
from apps.core.audit import audit
from apps.core.constants import SPORTS
from apps.core.models import AuditLog
from apps.payments.services import checkout_url
from apps.professional_profiles.decorators import pro_required

from . import services
from .forms import CancelEventForm, EventForm
from .models import EventRegistration, SportEvent
from .services import EventError

ORGANIZER = "organizer"


def _housekeeping():
    services.release_expired_holds()
    services.finish_past_events()


def event_list(request):
    _housekeeping()
    past = request.GET.get("quand") == "passes"
    if past:
        events = (
            SportEvent.objects.filter(status=SportEvent.Status.FINISHED, organizer__is_active=True)
            .select_related("organizer", "organizer__profile")
            .order_by("-starts_at")
        )
    else:
        events = services.upcoming_events()
    query = (request.GET.get("q") or "").strip()[:80]
    sport = request.GET.get("sport") or ""
    city = (request.GET.get("ville") or "").strip()[:60]
    if query:
        events = events.filter(Q(title__icontains=query) | Q(description__icontains=query) | Q(venue__icontains=query))
    if sport in dict(SPORTS):
        events = events.filter(sport=sport)
    if city:
        events = events.filter(city__icontains=city)
    page = Paginator(events, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "events/list.html",
        {"page": page, "query": query, "sport": sport, "city": city, "sports": SPORTS, "past": past, "filtered": bool(query or sport or city)},
    )


def event_detail(request, slug):
    _housekeeping()
    event = get_object_or_404(SportEvent.objects.select_related("organizer", "organizer__profile"), slug=slug)
    is_owner = request.user.is_authenticated and request.user.pk == event.organizer_id
    if event.status == SportEvent.Status.DRAFT and not (is_owner or request.user.is_staff):
        raise Http404
    registration = None
    if request.user.is_authenticated:
        registration = (
            EventRegistration.objects.filter(event=event, member=request.user)
            .filter(services.holding_filter())
            .select_related("payment")
            .first()
        )
    left = services.places_left(event)
    attendees = (
        event.registrations.filter(status=EventRegistration.Status.CONFIRMED)
        .select_related("member", "member__profile")
        .order_by("confirmed_at")[:12]
    )
    hours_left = (event.starts_at - timezone.now()).total_seconds() / 3600
    return render(
        request,
        "events/detail.html",
        {
            "event": event,
            "is_owner": is_owner,
            "registration": registration,
            "places_left": left,
            "taken": event.capacity - left,
            "fill_percent": round(100 * (event.capacity - left) / event.capacity) if event.capacity else 0,
            "attendees": attendees,
            "can_cancel": registration is not None and (registration.status == "pending" or hours_left >= services.FREE_CANCELLATION_HOURS),
            "cancel_form": CancelEventForm(),
        },
    )


@member_required
@require_POST
def register(request, slug):
    event = get_object_or_404(SportEvent, slug=slug)
    try:
        registration = services.register(event, request.user)
    except EventError as error:
        messages.info(request, str(error))
        return redirect(event.get_absolute_url())
    if registration.payment_id:
        return redirect(checkout_url(registration.payment))
    messages.success(request, f"Tu es inscrit à « {event.title} ». À bientôt !")
    return redirect(event.get_absolute_url())


@member_required
@require_POST
def cancel_registration(request, pk):
    registration = get_object_or_404(EventRegistration.objects.select_related("event"), pk=pk, member=request.user)
    try:
        registration = services.cancel_by_member(registration, request.user)
    except EventError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            "Désinscription enregistrée. Tu es remboursé intégralement." if registration.status == "refunded" else "Désinscription enregistrée.",
        )
    return redirect(registration.event.get_absolute_url())


@member_required
def my_registrations(request):
    _housekeeping()
    registrations = (
        EventRegistration.objects.filter(member=request.user)
        .select_related("event", "event__organizer", "payment", "payment__receipt")
        .order_by("-event__starts_at")
    )
    upcoming = [r for r in registrations if r.is_active and r.event.is_upcoming and r.event.status == SportEvent.Status.PUBLISHED]
    history = [r for r in registrations if r not in upcoming]
    return render(request, "events/mine.html", {"upcoming": upcoming, "history": history[:30]})


# --- Espace organisateur ----------------------------------------------------------------------------


@pro_required(ORGANIZER)
def organized(request):
    _housekeeping()
    events = list(SportEvent.objects.filter(organizer=request.user).order_by("-starts_at"))
    for event in events:
        event.taken = services.taken_places(event)
    return render(request, "events/organized.html", {"events": events})


@pro_required(ORGANIZER)
@require_http_methods(["GET", "POST"])
def event_create(request):
    form = EventForm(request.POST or None, request.FILES or None, instance=SportEvent(organizer=request.user))
    if request.method == "POST" and form.is_valid():
        event = form.save()
        audit(AuditLog.Action.CREATE, request=request, target=event, message="Événement créé")
        messages.success(request, "Événement enregistré en brouillon. Publie-le quand tout est prêt.")
        return redirect("events:organized")
    return render(request, "events/form.html", {"form": form, "event": None})


def _own_event(request, pk) -> SportEvent:
    return get_object_or_404(SportEvent, pk=pk, organizer=request.user)


@pro_required(ORGANIZER)
@require_http_methods(["GET", "POST"])
def event_edit(request, pk):
    event = _own_event(request, pk)
    if event.status in (SportEvent.Status.CANCELLED, SportEvent.Status.FINISHED):
        messages.info(request, "Un événement annulé ou terminé ne se modifie plus.")
        return redirect("events:organized")
    form = EventForm(request.POST or None, request.FILES or None, instance=event)
    if request.method == "POST" and form.is_valid():
        form.save()
        audit(AuditLog.Action.UPDATE, request=request, target=event, message="Événement modifié")
        messages.success(request, "Événement mis à jour.")
        return redirect("events:organized")
    return render(request, "events/form.html", {"form": form, "event": event})


@pro_required(ORGANIZER)
@require_POST
def event_publish(request, pk):
    event = _own_event(request, pk)
    try:
        services.publish(event, request.user)
    except EventError as error:
        messages.error(request, str(error))
    else:
        audit(AuditLog.Action.UPDATE, request=request, target=event, message="Événement publié")
        messages.success(request, "Événement publié : les inscriptions sont ouvertes.")
    return redirect("events:organized")


@pro_required(ORGANIZER)
@require_POST
def event_cancel(request, pk):
    event = _own_event(request, pk)
    form = CancelEventForm(request.POST)
    reason = form.cleaned_data["reason"] if form.is_valid() else ""
    try:
        touched = services.cancel_event(event, request.user, reason)
    except EventError as error:
        messages.error(request, str(error))
    else:
        audit(AuditLog.Action.UPDATE, request=request, target=event, message=f"Événement annulé ({touched} inscrits)")
        messages.success(request, f"Événement annulé. {touched} inscrit(s) prévenu(s) et remboursé(s) si besoin.")
    return redirect("events:organized")


@pro_required(ORGANIZER)
def registrations(request, pk):
    _housekeeping()
    event = _own_event(request, pk)
    items = event.registrations.select_related("member", "member__profile", "payment").order_by("status", "-created_at")
    return render(
        request,
        "events/registrations.html",
        {
            "event": event,
            "active": [r for r in items if r.is_active],
            "closed": [r for r in items if not r.is_active],
            "places_left": services.places_left(event),
        },
    )


@pro_required(ORGANIZER)
@require_POST
def remove_registration(request, pk):
    registration = get_object_or_404(EventRegistration.objects.select_related("event"), pk=pk, event__organizer=request.user)
    try:
        services.cancel_by_organizer(registration, request.user)
    except EventError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Inscription retirée ; le membre est prévenu (et remboursé si besoin).")
    return redirect("events:registrations", pk=registration.event_id)
