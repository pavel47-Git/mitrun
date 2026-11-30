from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import Http404
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.accounts.decorators import member_required
from apps.core.security import next_url_from_request
from apps.facilities.models import Facility
from apps.professional_profiles.models import CoachProfile, PROFILE_MODELS

from .models import Review
from .services import ReviewError, pro_summary, save_review

User = get_user_model()


class ReviewForm(forms.Form):
    rating = forms.TypedChoiceField(
        label="Note", coerce=int, choices=[(i, f"{i} / 5") for i in range(1, 6)],
        error_messages={"required": "Choisissez une note de 1 à 5."},
    )
    comment = forms.CharField(label="Ton avis", required=False, max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))


def _resolve_target(target_type: str, target_id: int):
    """Renvoie (pro, url de retour) pour l'objet noté, ou lève 404."""
    if target_type == Review.Target.COACH:
        coach = get_object_or_404(CoachProfile.objects.select_related("user"), user_id=target_id, is_active=True)
        return coach.user, reverse("profiles:detail", args=[coach.user.username]) + "#avis"
    if target_type == Review.Target.FACILITY:
        facility = get_object_or_404(Facility, pk=target_id, status=Facility.Status.PUBLISHED)
        return facility.manager, facility.get_absolute_url() + "#avis"
    if target_type == Review.Target.PRODUCT:
        from apps.marketplace.models import Product
        from apps.marketplace.services import is_purchasable

        product = get_object_or_404(Product.objects.select_related("shop", "shop__owner"), pk=target_id)
        if not is_purchasable(product):
            raise Http404
        return product.shop.owner, product.get_absolute_url() + "#avis"
    raise ReviewError("Objet inconnu.")


@require_POST
@member_required
def submit(request, target_type, target_id):
    if target_type not in Review.Target.values:
        return redirect("core:home")
    pro, back_url = _resolve_target(target_type, target_id)
    form = ReviewForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choisissez une note de 1 à 5.")
        return redirect(next_url_from_request(request, fallback=back_url))
    try:
        _, created = save_review(
            author=request.user,
            pro=pro,
            target_type=target_type,
            target_id=target_id,
            rating=form.cleaned_data["rating"],
            comment=form.cleaned_data["comment"],
            url=back_url,
        )
    except ReviewError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Merci, ton avis est publié." if created else "Ton avis a été mis à jour.")
    return redirect(next_url_from_request(request, fallback=back_url))


@require_POST
@member_required
def delete(request, pk):
    review = get_object_or_404(Review, pk=pk, author=request.user)
    review.delete()
    messages.info(request, "Ton avis a été supprimé.")
    return redirect(next_url_from_request(request, fallback="/"))


@member_required
def mine(request):
    """Avis reçus par le pro (toutes activités confondues)."""
    is_pro = any(model.objects.filter(user=request.user).exists() for model in PROFILE_MODELS.values())
    reviews = Review.objects.filter(pro=request.user).select_related("author", "author__profile")
    page = Paginator(reviews, 20).get_page(request.GET.get("page"))
    facility_names = dict(Facility.objects.filter(manager=request.user).values_list("pk", "name"))
    return render(
        request,
        "reviews/mine.html",
        {"page": page, "summary": pro_summary(request.user), "is_pro": is_pro, "facility_names": facility_names},
    )
