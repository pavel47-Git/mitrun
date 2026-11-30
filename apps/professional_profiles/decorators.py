from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse

from apps.accounts.decorators import member_required

from .services import validated_activities


def pro_required(activity: str):
    """Réservé aux membres dont l’activité pro est validée et active."""

    def decorator(view_func):
        @wraps(view_func)
        @member_required
        def wrapped(request, *args, **kwargs):
            if activity not in validated_activities(request.user):
                messages.info(request, "Cette page est réservée aux pros dont l’activité est validée.")
                return redirect(f"{reverse('pro:apply')}?activite={activity}")
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
