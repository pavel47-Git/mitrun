from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.decorators import member_required, staff_required
from apps.core.ratelimit import rate_limit
from apps.payments.models import Payment
from apps.payments.services import PaymentError, checkout_url
from apps.professional_profiles.services import validated_activities

from . import options, referral
from .forms import PayoutForm, ReceiptLookupForm, VerificationDecisionForm
from .models import BoostSubscription, PlatformSettings, Receipt, ReferralReward, VerificationRequest
from .receipts import receipt_qr_svg, verification_url


# --- Reçus ------------------------------------------------------------------------


@member_required
def my_receipts(request):
    receipts = (
        Receipt.objects.filter(Q(payment__payer=request.user) | Q(payment__beneficiary=request.user))
        .select_related("payment", "payment__payer", "payment__beneficiary")
        .order_by("-issued_at")
    )
    page = Paginator(receipts, 20).get_page(request.GET.get("page"))
    return render(request, "finance/receipt_list.html", {"page": page})


def _receipt_for(request, number) -> Receipt:
    receipt = get_object_or_404(
        Receipt.objects.select_related("payment", "payment__payer", "payment__beneficiary"), number=number
    )
    if not receipt.can_view(request.user):
        raise Http404
    return receipt


def _receipt_context(request, receipt: Receipt) -> dict:
    return {
        "receipt": receipt,
        "payment": receipt.payment,
        "show_commission": receipt.can_view_commission(request.user),
        "qr_svg": mark_safe(receipt_qr_svg(request, receipt)),
        "verify_url": verification_url(request, receipt),
    }


@member_required
def receipt_detail(request, number):
    receipt = _receipt_for(request, number)
    return render(request, "finance/receipt_detail.html", _receipt_context(request, receipt))


@member_required
def receipt_download(request, number):
    """Reçu autonome (HTML avec styles intégrés), à conserver ou imprimer en PDF."""
    receipt = _receipt_for(request, number)
    html = render_to_string("finance/receipt_standalone.html", _receipt_context(request, receipt), request=request)
    response = HttpResponse(html, content_type="text/html; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="recu-{receipt.number}.html"'
    return response


def receipt_verify(request, token):
    """Vérification publique d'un reçu par le jeton de son QR code (RG17)."""
    receipt = Receipt.objects.select_related("payment", "payment__payer", "payment__beneficiary").filter(token=token).first()
    return render(request, "finance/receipt_verify.html", {"receipt": receipt}, status=200 if receipt else 404)


@require_http_methods(["GET"])
@rate_limit("search", methods=("GET",))
def receipt_lookup(request):
    form = ReceiptLookupForm(request.GET or None)
    if request.GET and form.is_valid():
        receipt = Receipt.objects.filter(
            number=form.cleaned_data["number"], token__startswith=form.cleaned_data["code"]
        ).first()
        if receipt is not None:
            return redirect("finance:receipt_verify", token=receipt.token)
        form.add_error(None, "Aucun reçu ne correspond à ce numéro et à ce code.")
    return render(request, "finance/receipt_lookup.html", {"form": form})


# --- Booster et badge Vérifié --------------------------------------------------------------


def _require_pro(request):
    if not validated_activities(request.user):
        messages.info(request, "Le Booster et le badge Vérifié sont réservés aux comptes pro validés.")
        return redirect("pro:apply")
    return None


@member_required
def pro_options(request):
    blocked = _require_pro(request)
    if blocked:
        return blocked
    user = request.user
    return render(
        request,
        "finance/pro_options.html",
        {
            "platform": PlatformSettings.load(),
            "is_boosted": options.is_boosted(user),
            "boost_end": options.boost_end(user),
            "boosts": BoostSubscription.objects.filter(user=user, is_cancelled=False)[:5],
            "is_verified": options.is_verified(user),
            "verified_until": options.verified_until(user),
            "open_request": options.open_request(user),
            "last_request": VerificationRequest.objects.filter(user=user).exclude(
                status=VerificationRequest.Status.CANCELLED
            ).first(),
        },
    )


@require_POST
@member_required
def booster_buy(request):
    blocked = _require_pro(request)
    if blocked:
        return blocked
    payment = options.start_booster_purchase(request.user)
    return redirect(checkout_url(payment))


@require_POST
@member_required
def verification_request(request):
    blocked = _require_pro(request)
    if blocked:
        return blocked
    try:
        payment = options.start_verification_request(request.user)
    except (options.OptionError, PaymentError) as error:
        messages.error(request, str(error))
        return redirect("finance:pro_options")
    return redirect(checkout_url(payment))


@staff_required
def certifications(request):
    pending = (
        VerificationRequest.objects.filter(status=VerificationRequest.Status.PENDING)
        .select_related("user", "user__profile", "payment")
        .order_by("paid_at")
    )
    recent = (
        VerificationRequest.objects.filter(
            status__in=[VerificationRequest.Status.APPROVED, VerificationRequest.Status.REJECTED]
        )
        .select_related("user", "reviewed_by")
        .order_by("-reviewed_at")[:10]
    )
    return render(
        request, "finance/certifications.html", {"pending": pending, "recent": recent, "nav_active": "certifications"}
    )


@require_POST
@staff_required
def certification_decision(request, pk):
    verification = get_object_or_404(VerificationRequest, pk=pk)
    form = VerificationDecisionForm(request.POST)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("finance:certifications")
    try:
        if form.cleaned_data["decision"] == "approve":
            options.approve_verification(verification, request.user, form.cleaned_data["message"], http_request=request)
            messages.success(request, f"Badge Vérifié accordé à @{verification.user.username}.")
        else:
            options.reject_verification(verification, request.user, form.cleaned_data["message"], http_request=request)
            messages.info(request, f"Badge refusé : @{verification.user.username} est remboursé.")
    except options.OptionError as error:
        messages.error(request, str(error))
    return redirect("finance:certifications")


# --- Parrainage -----------------------------------------------------------------------------


@member_required
@require_http_methods(["GET", "POST"])
def referral_page(request):
    user = request.user
    form = PayoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        result = referral.request_payout(user, form.cleaned_data["method"], form.cleaned_data["phone"])
        if result["paid"]:
            total = sum(reward.amount for reward in result["paid"])
            messages.success(request, f"Versement de {total:.0f} XAF effectué (réf. {result['reference']}).")
        if result["refused"]:
            messages.warning(request, f"{len(result['refused'])} récompense(s) refusée(s) : voir le motif ci-dessous.")
        if not result["paid"] and not result["refused"]:
            messages.info(request, "Aucune récompense disponible pour le moment.")
        return redirect("finance:referral")

    rewards = ReferralReward.objects.filter(sponsor=user).select_related("referee")
    available = rewards.filter(status=ReferralReward.Status.AVAILABLE).aggregate(total=Sum("amount"))["total"] or 0
    paid = rewards.filter(status=ReferralReward.Status.PAID).aggregate(total=Sum("amount"))["total"] or 0
    referees = user.referrals.select_related("profile").order_by("-date_joined")
    rewarded_ids = set(rewards.values_list("referee_id", flat=True))
    invite_url = request.build_absolute_uri(reverse("accounts:register")) + f"?ref={user.referral_code}"
    return render(
        request,
        "finance/referral.html",
        {
            "form": form,
            "rewards": rewards,
            "available": available,
            "paid": paid,
            "referees": referees,
            "rewarded_ids": rewarded_ids,
            "invite_url": invite_url,
            "platform": PlatformSettings.load(),
            "payment_statuses": Payment.Status,
        },
        status=400 if request.method == "POST" else 200,
    )
