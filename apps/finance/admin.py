from django.contrib import admin

from .models import BoostSubscription, LedgerEntry, PlatformSettings, ProClick, Receipt, ReferralReward, VerificationRequest


class ReadOnlyAdmin(admin.ModelAdmin):
    """Grand livre, reçus : lecture seule (cahier des charges, 11.3)."""

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PlatformSettings)
class PlatformSettingsAdmin(admin.ModelAdmin):
    list_display = ("__str__", "commission_rate", "booster_price", "verified_price", "updated_at")

    def has_add_permission(self, request):
        return not PlatformSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LedgerEntry)
class LedgerEntryAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "payment", "kind", "beneficiary", "gross", "commission", "net", "franchise_applied", "refunded_at")
    list_filter = ("kind", "activity", "franchise_applied")
    search_fields = ("payment__reference", "beneficiary__username")


@admin.register(Receipt)
class ReceiptAdmin(ReadOnlyAdmin):
    list_display = ("number", "issued_at", "object_label", "amount", "method_label")
    search_fields = ("number", "payment__reference", "payment__payer__username")


@admin.register(ProClick)
class ProClickAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "kind", "target_id", "owner")
    list_filter = ("kind",)


@admin.register(BoostSubscription)
class BoostSubscriptionAdmin(ReadOnlyAdmin):
    list_display = ("user", "starts_at", "ends_at", "is_cancelled")


@admin.register(VerificationRequest)
class VerificationRequestAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "user", "status", "starts_at", "ends_at", "reviewed_by")
    list_filter = ("status",)


@admin.register(ReferralReward)
class ReferralRewardAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "sponsor", "referee", "amount", "status", "payout_reference")
    list_filter = ("status",)
