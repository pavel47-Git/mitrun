from django.contrib import admin, messages

from .models import CoachProfile, FacilityManagerProfile, OrganizerProfile, ProfessionalApplication, SellerProfile
from .services import ApplicationError, approve_application


@admin.register(ProfessionalApplication)
class ProfessionalApplicationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "activity", "status", "reviewed_by", "reviewed_at")
    list_filter = ("status", "activity")
    search_fields = ("user__username", "user__email", "structure_name", "city")
    raw_id_fields = ("user", "reviewed_by")
    readonly_fields = ("accepted_pro_terms_at", "pro_terms_version", "reviewed_by", "reviewed_at", "created_at")
    actions = ["approve_selected"]

    @admin.action(description="Accepter les demandes sélectionnées")
    def approve_selected(self, request, queryset):
        done = 0
        for application in queryset:
            try:
                approve_application(application, request.user, request=request)
                done += 1
            except ApplicationError:
                continue
        self.message_user(request, f"{done} demande(s) acceptée(s).", messages.SUCCESS)


class ProProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "city", "is_active", "validated_at")
    list_filter = ("is_active",)
    search_fields = ("user__username", "city")
    raw_id_fields = ("user", "application")


@admin.register(CoachProfile)
class CoachProfileAdmin(ProProfileAdmin):
    list_display = ("user", "disciplines_list", "city", "experience_years", "is_active", "validated_at")
    list_filter = ("is_active", "discipline")
    # La discipline principale découle de la liste (la première) : elle n'est pas saisie à part.
    readonly_fields = ("discipline",)

    @admin.display(description="disciplines")
    def disciplines_list(self, obj):
        return obj.get_disciplines_display()


admin.site.register(FacilityManagerProfile, ProProfileAdmin)
admin.site.register(SellerProfile, ProProfileAdmin)
admin.site.register(OrganizerProfile, ProProfileAdmin)
