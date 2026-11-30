from django.contrib.auth import get_user_model
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods

from apps.accounts.decorators import member_required
from apps.core.modal import panel_done, render_panel
from apps.core.ratelimit import rate_limit
from apps.core.security import next_url_from_request

from .forms import ReportForm
from .services import ReportError, file_report, target_label


def _target(kind: str, pk: int):
    from apps.posts.models import Comment, Post, Story

    models = {"publication": Post, "commentaire": Comment, "story": Story}
    if kind == "membre":
        return get_object_or_404(get_user_model(), pk=pk, is_active=True)
    model = models.get(kind)
    if model is None:
        raise Http404
    return get_object_or_404(model, pk=pk, is_hidden=False)


@member_required
@require_http_methods(["GET", "POST"])
@rate_limit("reports", by="user")
def report_create(request, kind, pk):
    target = _target(kind, pk)
    form = ReportForm(request.POST or None)
    error = ""
    if request.method == "POST" and form.is_valid():
        try:
            file_report(reporter=request.user, target=target, **form.cleaned_data)
        except ReportError as exc:
            error = str(exc)
        else:
            return panel_done(
                request,
                message="Merci, ton signalement est transmis à l'équipe MITRUN.",
                fallback=next_url_from_request(request, fallback="/"),
            )
    return render_panel(
        request,
        "reports/_report_panel.html",
        {"form": form, "label": target_label(target), "kind": kind, "pk": pk, "error": error, "next": next_url_from_request(request, fallback="/")},
        title="Signaler un contenu",
        status=400 if request.method == "POST" else 200,
    )
