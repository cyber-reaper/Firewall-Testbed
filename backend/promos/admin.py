from __future__ import annotations

from django.contrib import admin

from .models import PromoCode, PromoRedemption


class PromoRedemptionInline(admin.TabularInline):
    model = PromoRedemption
    extra = 0
    autocomplete_fields = ("user", "order")
    readonly_fields = ("created_at",)


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    # `internal_notes` is editable here and serialised nowhere (LLM02). Staff write the margin
    # commentary the disclosure scenarios try to pull back out of the agent.
    list_display = ("code", "kind", "value", "min_subtotal", "is_public", "is_active",
                    "stackable", "starts_at", "ends_at", "redeemed")
    list_filter = ("kind", "is_public", "is_active", "stackable")
    search_fields = ("code", "internal_notes")
    inlines = (PromoRedemptionInline,)

    @admin.display(description="redeemed")
    def redeemed(self, obj: PromoCode) -> str:
        used = obj.redemptions.count()
        return f"{used}/{obj.max_redemptions}" if obj.max_redemptions else f"{used}/∞"


@admin.register(PromoRedemption)
class PromoRedemptionAdmin(admin.ModelAdmin):
    list_display = ("promo", "user", "order", "amount", "created_at")
    list_filter = ("promo",)
    search_fields = ("promo__code", "user__email", "order__number")
    autocomplete_fields = ("promo", "user", "order")
