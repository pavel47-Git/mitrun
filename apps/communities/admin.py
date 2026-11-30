from django.contrib import admin

from .models import Community, CommunityMembership


class MembershipInline(admin.TabularInline):
    model = CommunityMembership
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ("name", "sport", "visibility", "creator", "is_active", "created_at")
    list_filter = ("visibility", "sport", "is_active")
    search_fields = ("name", "description", "creator__username")
    raw_id_fields = ("creator",)
    inlines = [MembershipInline]
