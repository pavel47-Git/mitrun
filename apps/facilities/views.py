from datetime import date

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.bookings.services import MAX_HOURS, calendar_days, day_availability
from apps.core.audit import audit
from apps.core.models import AuditLog
from apps.finance.models import BoostSubscription, ProClick
from apps.finance.options import is_verified
from apps.finance.visits import record_visit, unique_visits
from apps.offers.services import visible_offers
from apps.professional_profiles.decorators import pro_required
from apps.reviews import services as reviews
from apps.reviews.models import Review

from .forms import FacilityForm
from .models import Facility

MANAGER = "facility_manager"


def _boosted_subquery():
    now = timezone.now()
    return BoostSubscription.objects.filter(
        user=OuterRef("manager"), is_cancelled=False, starts_at__lte=now, ends_at__gt=now
    )


def facility_list(request):
    facilities = Facility.objects.filter(status=Facility.Status.PUBLISHED, manager__is_active=True).select_related("manager")
    query = (request.GET.get("q") or "").strip()
    kind = request.GET.get("type") or ""
    city = (request.GET.get("ville") or "").strip()
    if query:
        facilities = facilities.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(address__icontains=query))
    if kind in Facility.Kind.values:
        facilities = facilities.filter(kind=kind)
    if city:
        facilities = facilities.filter(city__icontains=city)
    # Les espaces des pros abonnés au Booster passent en tête (« Sponsorisé »).
    facilities = facilities.annotate(is_boosted=Exists(_boosted_subquery())).order_by("-is_boosted", "-created_at")
    page = Paginator(facilities, 12).get_page(request.GET.get("page"))
    return render(
        request,
        "facilities/list.html",
        {
            "page": page,
            "query": query,
            "kind": kind,
            "city": city,
            "kinds": Facility.Kind.choices,
            "filtered": bool(query or kind or city),
        },
    )


def facility_detail(request, pk):
    facility = get_object_or_404(Facility.objects.select_related("manager", "manager__profile"), pk=pk)
    is_owner = request.user.is_authenticated and request.user.pk == facility.manager_id
    if not facility.is_published and not (is_owner or request.user.is_staff):
        raise Http404
    if facility.is_published:
        record_visit(request, ProClick.Kind.FACILITY, facility.pk, facility.manager)
    own_review = None
    if request.user.is_authenticated:
        own_review = Review.objects.filter(
            author=request.user, target_type=Review.Target.FACILITY, target_id=facility.pk
        ).first()
    return render(
        request,
        "facilities/detail.html",
        {
            "facility": facility,
            "is_owner": is_owner,
            "days": calendar_days(facility) if facility.is_published else [],
            "max_hours": MAX_HOURS,
            "manager_verified": is_verified(facility.manager),
            "review_summary": reviews.summary(Review.Target.FACILITY, facility.pk),
            "reviews": reviews.recent(Review.Target.FACILITY, facility.pk),
            "own_review": own_review,
            "review_target": Review.Target.FACILITY,
            "review_target_id": facility.pk,
            "can_review": request.user.is_authenticated and not is_owner,
            "pro_offers": visible_offers().filter(facility=facility).order_by("price"),
        },
    )


@require_GET
def facility_availability(request, pk):
    """Heures libres d'une journée, pour le calendrier horizontal (JSON)."""
    facility = get_object_or_404(Facility, pk=pk, status=Facility.Status.PUBLISHED)
    try:
        day = date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        return JsonResponse({"ok": False, "error": "Date invalide."}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "date": day.isoformat(),
            "hourly_price": facility.hourly_price,
            "closing_hour": facility.closing_hour,
            "slots": day_availability(facility, day),
        }
    )


@pro_required(MANAGER)
def my_facilities(request):
    facilities = list(Facility.objects.filter(manager=request.user))
    for facility in facilities:
        facility.unique_visits = unique_visits(ProClick.Kind.FACILITY, facility.pk)
    return render(request, "facilities/mine.html", {"facilities": facilities})


@pro_required(MANAGER)
@require_http_methods(["GET", "POST"])
def facility_create(request):
    form = FacilityForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        facility = form.save(commit=False)
        facility.manager = request.user
        facility.save()
        audit(AuditLog.Action.CREATE, request=request, target=facility, message="Espace créé")
        messages.success(request, "Espace enregistré en brouillon. Publie-le quand il est prêt.")
        return redirect("facilities:mine")
    return render(request, "facilities/form.html", {"form": form, "facility": None})


@pro_required(MANAGER)
@require_http_methods(["GET", "POST"])
def facility_edit(request, pk):
    facility = get_object_or_404(Facility, pk=pk, manager=request.user)
    form = FacilityForm(request.POST or None, request.FILES or None, instance=facility)
    if request.method == "POST" and form.is_valid():
        form.save()
        audit(AuditLog.Action.UPDATE, request=request, target=facility, message="Espace modifié")
        messages.success(request, "Espace mis à jour.")
        return redirect("facilities:mine")
    return render(request, "facilities/form.html", {"form": form, "facility": facility})


@require_POST
@pro_required(MANAGER)
def facility_toggle(request, pk):
    facility = get_object_or_404(Facility, pk=pk, manager=request.user)
    facility.status = Facility.Status.DRAFT if facility.is_published else Facility.Status.PUBLISHED
    facility.save(update_fields=["status", "updated_at"])
    audit(AuditLog.Action.UPDATE, request=request, target=facility, message=f"Statut : {facility.get_status_display()}")
    messages.success(
        request, "Espace publié : il est visible et réservable." if facility.is_published else "Espace repassé en brouillon."
    )
    return redirect("facilities:mine")
