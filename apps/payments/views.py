from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.decorators import member_required
from apps.core.ratelimit import rate_limit

from .forms import METHOD_DETAILS, MethodForm
from .models import Payment
from .services import PaymentError, checkout_url, choose_method, complete_payment, retry_payment, simulation_enabled


def _own_payment(request, reference) -> Payment:
    payment = get_object_or_404(Payment.objects.select_related("beneficiary", "payer"), reference=reference)
    if payment.payer_id != request.user.pk:
        raise Http404
    return payment


def _after_success_url(payment: Payment) -> str:
    receipt = getattr(payment, "receipt", None)
    if receipt is not None:
        return reverse("finance:receipt_detail", args=[receipt.number])
    return reverse("accounts:dashboard")


@never_cache
@member_required
@require_http_methods(["GET", "POST"])
@rate_limit("payments", by="user")
def checkout(request, reference):
    """Étape 1 : récapitulatif et choix du moyen de paiement."""
    payment = _own_payment(request, reference)
    if payment.status == Payment.Status.SUCCEEDED:
        return redirect(_after_success_url(payment))

    form = MethodForm(request.POST or None, initial={"method": payment.method, "phone": payment.phone})
    if request.method == "POST" and payment.is_pending and simulation_enabled() and form.is_valid():
        choose_method(payment, form.cleaned_data["method"], form.cleaned_data["phone"])
        return redirect("payments:gateway", reference=payment.reference)

    return render(
        request,
        "payments/checkout.html",
        {"payment": payment, "form": form, "simulation": simulation_enabled()},
        status=400 if request.method == "POST" else 200,
    )


@never_cache
@member_required
@require_http_methods(["GET", "POST"])
@rate_limit("payments", by="user")
def gateway(request, reference):
    """Étape 2 : page de paiement sécurisé (simulation) : réussi, échoué ou annulé."""
    payment = _own_payment(request, reference)
    if not simulation_enabled():
        raise Http404
    if payment.status == Payment.Status.SUCCEEDED:
        return redirect(_after_success_url(payment))
    if payment.is_pending and not payment.method:
        return redirect("payments:checkout", reference=payment.reference)

    if request.method == "POST":
        outcome = request.POST.get("outcome", "")
        try:
            payment = complete_payment(payment, outcome, request=request)
        except PaymentError as error:
            messages.error(request, str(error))
            return redirect("payments:checkout", reference=payment.reference)
        if payment.status == Payment.Status.SUCCEEDED:
            messages.success(request, f"Paiement de {payment.amount:,.0f} XAF réussi. Voici ton reçu.".replace(",", " "))
            return redirect(_after_success_url(payment))
        if payment.status == Payment.Status.FAILED:
            messages.error(request, "Le paiement a échoué. Aucun montant n'a été débité : tu peux réessayer.")
        elif payment.status == Payment.Status.CANCELLED:
            messages.info(request, "Paiement annulé.")
            return redirect(payment.return_url or reverse("accounts:dashboard"))
        return redirect("payments:checkout", reference=payment.reference)

    return render(
        request,
        "payments/gateway.html",
        {"payment": payment, "method": METHOD_DETAILS.get(payment.method, ("", "", ""))},
    )


@require_POST
@member_required
def retry(request, reference):
    payment = _own_payment(request, reference)
    try:
        new_payment = retry_payment(payment)
    except PaymentError as error:
        messages.error(request, str(error))
        return redirect("payments:checkout", reference=payment.reference)
    return redirect(checkout_url(new_payment))
