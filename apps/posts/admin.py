from django.contrib import admin

from .models import Comment, Post, PostMedia, Story


class PostMediaInline(admin.TabularInline):
    model = PostMedia
    extra = 0


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("created_at", "author", "kind", "is_share", "like_count", "comment_count", "share_count", "is_hidden")
    list_filter = ("kind", "is_hidden", "is_share")
    search_fields = ("text", "author__username")
    raw_id_fields = ("author", "shared_from", "product", "facility", "offer")
    inlines = [PostMediaInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("created_at", "author", "post", "parent", "like_count", "is_hidden")
    list_filter = ("is_hidden",)
    search_fields = ("text", "author__username")
    raw_id_fields = ("author", "post", "parent", "reply_to")


@admin.register(Story)
class StoryAdmin(admin.ModelAdmin):
    list_display = ("created_at", "author", "kind", "expires_at", "is_hidden")
    list_filter = ("kind", "is_hidden")
    search_fields = ("author__username", "text")
    raw_id_fields = ("author",)
