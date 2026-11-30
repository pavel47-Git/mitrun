"""Réponse d'une vue « fenêtre » : fragment pour la fenêtre commune, page complète sinon."""

from django.http import JsonResponse
from django.shortcuts import render

from .http import is_ajax


def render_panel(request, panel_template: str, context: dict, *, title: str = "", sheets=(), status: int = 200):
    context = {**context, "in_modal": is_ajax(request)}
    if context["in_modal"]:
        return render(request, panel_template, context, status=status)
    return render(
        request,
        "partials/modal_page.html",
        {**context, "panel_template": panel_template, "page_title": title, "extra_sheets": list(sheets)},
        status=status,
    )


def panel_done(request, *, message: str, redirect: str = "", reload: bool = False, level: str = "success", fallback=None):
    """Fin d'une action en fenêtre : JSON pour le JavaScript, redirection sinon."""
    from django.contrib import messages
    from django.shortcuts import redirect as go

    if is_ajax(request):
        payload = {"ok": True, "message": message, "level": level}
        if redirect:
            payload["redirect"] = redirect
        if reload:
            payload["reload"] = True
        return JsonResponse(payload)
    getattr(messages, level if level in ("success", "info", "warning", "error") else "success")(request, message)
    return go(redirect or fallback or "/")
