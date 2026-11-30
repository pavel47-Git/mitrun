from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.decorators import member_required

from .models import Notification
from .services import mark_all_read, mark_read, unread_count


@member_required
def notification_list(request):
    queryset = Notification.objects.filter(recipient=request.user)
    page = Paginator(queryset, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "notifications/list.html",
        {"page": page, "unread": unread_count(request.user)},
    )


@member_required
def notification_open(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    mark_read(notification)
    return redirect(notification.url or "notifications:list")


@require_POST
@member_required
def notification_read_all(request):
    count = mark_all_read(request.user)
    if count:
        messages.success(request, "Toutes les notifications sont marquées comme lues.")
    return redirect("notifications:list")


@never_cache
@require_GET
@member_required
def notification_count(request):
    """Compteur de la cloche, interrogé régulièrement par le navigateur."""
    return JsonResponse({"unread": unread_count(request.user)})
