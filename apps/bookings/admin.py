from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("facility", "client", "start_at", "hours", "price", "status", "paid_at")
    list_filter = ("status",)
    search_fields = ("facility__name", "client__username")
    raw_id_fields = ("facility", "client", "payment")
    date_hierarchy = "start_at"
