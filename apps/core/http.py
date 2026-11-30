"""Petits utilitaires HTTP partagés par toutes les applications."""

from django.http import JsonResponse


def is_ajax(request) -> bool:
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def wants_json(request) -> bool:
    accept = request.headers.get("Accept", "")
    return "application/json" in accept or (is_ajax(request) and "text/html" not in accept)


def json_error(message: str, status: int = 400, **extra) -> JsonResponse:
    payload = {"ok": False, "error": message}
    payload.update(extra)
    return JsonResponse(payload, status=status)
