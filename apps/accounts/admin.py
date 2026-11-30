from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import LoginThrottle, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "referral_code", "is_staff", "date_joined")
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    search_fields = ("username", "email", "phone", "referral_code")
    readonly_fields = ("referral_code", "terms_accepted_at", "terms_version", "last_login", "date_joined")
    raw_id_fields = ("referred_by",)
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "MITRUN",
            {
                "fields": (
                    "phone",
                    "role",
                    "referral_code",
                    "referred_by",
                    "terms_accepted_at",
                    "terms_version",
                )
            },
        ),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "email", "password1", "password2"),
            },
        ),
    )


@admin.register(LoginThrottle)
class LoginThrottleAdmin(admin.ModelAdmin):
    list_display = ("identifier", "failures", "last_failure_at", "locked_until")
    search_fields = ("identifier",)
    readonly_fields = ("identifier", "failures", "last_failure_at")
