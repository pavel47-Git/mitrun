from django.contrib import admin

from .models import Facility


@admin.register(Facility)
class FacilityAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "city", "manager", "hourly_price", "status", "created_at")
    list_filter = ("status", "kind")
    search_fields = ("name", "city", "manager__username")
    raw_id_fields = ("manager",)
