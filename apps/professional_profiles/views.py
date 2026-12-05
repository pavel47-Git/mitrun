from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.decorators import member_required, staff_required
from apps.core.http import is_ajax
from apps.core.navigation import optional_reverse
from apps.core.security import next_url_from_request

from .forms import CoachProfileForm, DecisionForm, ProApplicationForm
from .models import CoachProfile, ProfessionalApplication
from .services import ApplicationError, approve_application, reject_application, submit_application, switch_mode


@member_required
@require_http_methods(["GET", "POST"])
def apply(request):
    initial = {}
    if request.GET.get("activite"):
        initial["activity"] = request.GET["activite"]
    form = ProApplicationForm(request.POST or None, user=request.user, initial=initial)
    in_modal = is_ajax(request)

    if request.method == "POST" and form.is_valid():
        application = submit_application(form.save(commit=False), request=request)
        messages.success(
            request,
            f"Demande « {application.get_activity_display()} » envoyée. L'équipe te répond rapidement par notification.",
        )
        target = reverse("accounts:dashboard")
        if in_modal:
            return JsonResponse({"ok": True, "redirect": target})
        return redirect(target)

    context = {
        "form": form,
        "in_modal": in_modal,
        "pro_terms_url": optional_reverse("core:pro_terms"),
        "applications": ProfessionalApplication.objects.filter(user=request.user)[:5],
    }
    template = "professional_profiles/_apply_panel.html" if in_modal else "professional_profiles/apply.html"
    return render(request, template, context, status=400 if request.method == "POST" else 200)


@member_required
@require_http_methods(["GET", "POST"])
def coach_profile(request):
    """Le coach modifie son profil : disciplines (1 à 5), tarif horaire de base, présentation…"""
    coach = CoachProfile.objects.filter(user=request.user).select_related("user").first()
    if coach is None:
        messages.info(request, "Cette page est réservée aux coachs validés par l'équipe.")
        return redirect("pro:apply")
    form = CoachProfileForm(request.POST or None, instance=coach, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profil coach enregistré : ta fiche publique est à jour.")
        return redirect("pro:coach_profile")
    return render(
        request,
        "professional_profiles/coach_profile.html",
        {"form": form, "coach": coach},
        status=400 if request.method == "POST" else 200,
    )


@require_POST
@member_required
def switch(request):
    """Changer de compte : compte personnel ou l'une des activités pro validées."""
    role = request.POST.get("role", "")
    try:
        switch_mode(request.user, role, request=request)
    except ApplicationError as error:
        messages.error(request, str(error))
    else:
        label = "ton compte personnel" if role == "athlete" else f"mode {request.user.get_role_display().lower()}"
        messages.success(request, f"Tu navigues maintenant avec {label}.")
    return redirect(next_url_from_request(request, fallback=reverse("accounts:dashboard")))


@staff_required
def review_list(request):
    status = request.GET.get("statut", ProfessionalApplication.Status.PENDING)
    if status not in ProfessionalApplication.Status.values:
        status = ProfessionalApplication.Status.PENDING
    applications = (
        ProfessionalApplication.objects.filter(status=status)
        .select_related("user", "user__profile", "reviewed_by")
        .order_by("created_at" if status == ProfessionalApplication.Status.PENDING else "-reviewed_at")
    )
    counts = {
        value: ProfessionalApplication.objects.filter(status=value).count()
        for value in ProfessionalApplication.Status.values
    }
    tabs = [
        {"value": value, "label": label, "count": counts[value], "active": value == status}
        for value, label in ProfessionalApplication.Status.choices
    ]
    return render(
        request,
        "professional_profiles/review_list.html",
        {"applications": applications, "tabs": tabs, "status": status, "nav_active": "demandes-pro"},
    )


@require_POST
@staff_required
def review_decision(request, pk):
    application = get_object_or_404(ProfessionalApplication, pk=pk)
    form = DecisionForm(request.POST)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("pro:review_list")
    try:
        if form.cleaned_data["decision"] == "approve":
            approve_application(application, request.user, request=request, message=form.cleaned_data["message"])
            messages.success(request, f"Demande de @{application.user.username} acceptée. Le membre est notifié.")
        else:
            reject_application(application, request.user, form.cleaned_data["message"], request=request)
            messages.info(request, f"Demande de @{application.user.username} refusée. Le motif lui a été envoyé.")
    except ApplicationError as error:
        messages.error(request, str(error))
    return redirect("pro:review_list")
