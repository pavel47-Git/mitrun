from django.contrib import admin

from .models import Conversation, ConversationMember, Message


class MemberInline(admin.TabularInline):
    model = ConversationMember
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("__str__", "kind", "last_message_at", "created_at")
    list_filter = ("kind",)
    raw_id_fields = ("community",)
    inlines = [MemberInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "sender", "conversation", "kind", "edited_at")
    list_filter = ("kind",)
    search_fields = ("text", "sender__username")
    raw_id_fields = ("conversation", "sender", "reply_to")
