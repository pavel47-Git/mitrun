from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("created_at", "author", "pro", "target_type", "target_id", "rating", "is_verified_client", "is_hidden")
    list_filter = ("target_type", "rating", "is_hidden", "is_verified_client")
    search_fields = ("author__username", "pro__username", "comment")
    raw_id_fields = ("author", "pro")
    list_editable = ("is_hidden",)
