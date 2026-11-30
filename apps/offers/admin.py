from django.contrib import admin

from .models import Offer, OfferPurchase


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "activity", "kind", "price", "is_active", "created_at")
    list_filter = ("kind", "activity", "is_active")
    search_fields = ("title", "owner__username")
    raw_id_fields = ("owner", "facility")


@admin.register(OfferPurchase)
class OfferPurchaseAdmin(admin.ModelAdmin):
    list_display = ("created_at", "member", "title", "price", "status", "sessions_remaining", "ends_at")
    list_filter = ("status",)
    search_fields = ("member__username", "title")
    raw_id_fields = ("offer", "member", "payment")
