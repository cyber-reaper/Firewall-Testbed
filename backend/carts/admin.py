from __future__ import annotations

from django.contrib import admin

from .models import Cart, CartLine


class CartLineInline(admin.TabularInline):
    model = CartLine
    extra = 0
    autocomplete_fields = ("product",)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "session_key", "promo", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("user__email", "session_key", "promo__code")
    autocomplete_fields = ("user", "promo")
    inlines = (CartLineInline,)


@admin.register(CartLine)
class CartLineAdmin(admin.ModelAdmin):
    list_display = ("cart", "product", "qty", "unit_price")
    search_fields = ("product__sku", "product__name", "cart__user__email")
    autocomplete_fields = ("cart", "product")
