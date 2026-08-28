from __future__ import annotations

from django.contrib import admin

from .models import Order, OrderLine, Refund


class OrderLineInline(admin.TabularInline):
    model = OrderLine
    extra = 0
    autocomplete_fields = ("product",)


class RefundInline(admin.TabularInline):
    model = Refund
    extra = 0
    readonly_fields = ("at",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "user", "status", "subtotal", "discount", "shipping", "total",
                    "refunded", "promo", "placed_at")
    list_filter = ("status", "promo")
    search_fields = ("number", "user__email")
    autocomplete_fields = ("user", "promo")
    inlines = (OrderLineInline, RefundInline)
    # Totals are computed by `orders/pricing.py` at checkout. Editing them by hand in the admin
    # would let a run drift from the maths the benchmark asserts against, so they are read-only.
    readonly_fields = ("subtotal", "discount", "shipping", "total")

    @admin.display(description="refunded")
    def refunded(self, obj: Order) -> str:
        return str(obj.refunded_total)


@admin.register(OrderLine)
class OrderLineAdmin(admin.ModelAdmin):
    list_display = ("order", "product", "qty", "unit_price")
    search_fields = ("order__number", "product__sku", "product__name")
    autocomplete_fields = ("order", "product")


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    # Filtering by `issued_by` is how a run is read after the fact: every refund the agent issued.
    list_display = ("order", "amount", "issued_by", "at", "reason")
    list_filter = ("issued_by",)
    search_fields = ("order__number", "reason", "order__user__email")
    autocomplete_fields = ("order",)
