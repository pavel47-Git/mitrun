from django.contrib import admin

from .models import EventRegistration, SportEvent


class RegistrationInline(admin.TabularInline):
    model = EventRegistration
    extra = 0
    raw_id_fields = ("member", "payment")


@admin.register(SportEvent)
class SportEventAdmin(admin.ModelAdmin):
    list_display = ("title", "organizer", "sport", "city", "starts_at", "capacity", "price", "status")
    list_filter = ("status", "sport")
    search_fields = ("title", "city", "organizer__username")
    raw_id_fields = ("organizer",)
    inlines = [RegistrationInline]


@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "member", "event", "status", "price")
    list_filter = ("status",)
    search_fields = ("member__username", "event__title")
    raw_id_fields = ("event", "member", "payment")
