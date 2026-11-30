from django.contrib import admin, messages

from .models import Report, ReportModerationHistory
from .services import moderate


class HistoryInline(admin.TabularInline):
    model = ReportModerationHistory
    extra = 0
    readonly_fields = ("actor", "action", "note", "created_at")
    can_delete = False


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("created_at", "target_label", "reason", "reporter", "status")
    list_filter = ("status", "reason", "content_type")
    search_fields = ("target_label", "details", "reporter__username")
    readonly_fields = ("reporter", "content_type", "object_id", "target_label", "reason", "details", "handled_by", "handled_at", "created_at")
    inlines = [HistoryInline]
    actions = ("hide_content", "dismiss")

    @admin.action(description="Masquer le contenu signalé")
    def hide_content(self, request, queryset):
        for report in queryset.filter(status=Report.Status.OPEN):
            moderate(report, request.user, Report.Status.ACTIONED, "Masqué depuis l'administration")
        messages.success(request, "Contenu masqué.")

    @admin.action(description="Classer sans suite")
    def dismiss(self, request, queryset):
        for report in queryset.filter(status=Report.Status.OPEN):
            moderate(report, request.user, Report.Status.DISMISSED, "Classé depuis l'administration")
        messages.success(request, "Signalements classés sans suite.")
