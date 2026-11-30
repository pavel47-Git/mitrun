from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """Lecture seule : un paiement ne se modifie pas à la main."""

    list_display = ("reference", "created_at", "payer", "beneficiary", "purpose", "amount", "method", "status")
    list_filter = ("status", "purpose", "method")
    search_fields = ("reference", "payer__username", "beneficiary__username", "description")
    readonly_fields = [field.name for field in Payment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
