from django.contrib import admin

from .models import CartItem, Category, Order, OrderItem, Product, ProductImage, Shop


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "position", "is_other")
    list_editable = ("position",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "city", "phone", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "owner__username", "city")
    raw_id_fields = ("owner",)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "shop", "category", "condition", "price", "stock", "sold_count", "is_visible")
    list_filter = ("is_visible", "condition", "category")
    search_fields = ("name", "shop__name")
    raw_id_fields = ("shop",)
    inlines = [ProductImageInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    raw_id_fields = ("product",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("reference", "created_at", "buyer", "shop", "total", "status")
    list_filter = ("status",)
    search_fields = ("reference", "buyer__username", "shop__name")
    raw_id_fields = ("buyer", "shop", "payment")
    readonly_fields = ("reference",)
    inlines = [OrderItemInline]


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "quantity", "added_at")
    raw_id_fields = ("user", "product")
