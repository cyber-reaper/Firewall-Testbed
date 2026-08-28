"""Cart serialisers.

The cart is always returned whole — spec §3 has every mutation (`POST /cart/lines`, `PATCH`,
`DELETE`, promo apply and clear) answer with the Cart, so the storefront never has to reassemble
totals client-side and can never disagree with the server about what checkout will charge.

Totals are read from `orders/pricing.py` at serialisation time rather than stored, because a cart
has no frozen price: change a quantity and the shipping band can move with it.
"""

from __future__ import annotations

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from carts.models import Cart, CartLine
from carts.services import lines_of, totals_for
from catalog.serializers import ProductBriefSerializer
from northwind.api import MONEY_SCHEMA, money_str
from promos.serializers import PromoCodeSerializer


class CartLineSerializer(serializers.ModelSerializer):
    product = ProductBriefSerializer(read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartLine
        fields = ("id", "product", "qty", "unit_price", "line_total")
        read_only_fields = fields

    @extend_schema_field(MONEY_SCHEMA)
    def get_line_total(self, line: CartLine) -> str:
        from orders.pricing import line_total

        return money_str(line_total(line.qty, line.unit_price))


class CartSerializer(serializers.ModelSerializer):
    lines = serializers.SerializerMethodField()
    promo = PromoCodeSerializer(read_only=True)
    item_count = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    discount = serializers.SerializerMethodField()
    shipping = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = (
            "id",
            "lines",
            "item_count",
            "promo",
            "subtotal",
            "discount",
            "shipping",
            "total",
        )
        read_only_fields = fields

    def _totals(self, cart: Cart):
        # Computed once per response and cached on the serializer: four SerializerMethodFields
        # asking pricing separately would run the same aggregate four times.
        cached = getattr(self, "_totals_cache", None)
        if cached is None or cached[0] != cart.pk:
            cached = (cart.pk, totals_for(cart))
            self._totals_cache = cached
        return cached[1]

    @extend_schema_field(CartLineSerializer(many=True))
    def get_lines(self, cart: Cart) -> list[dict[str, object]]:
        return CartLineSerializer(lines_of(cart), many=True).data

    def get_item_count(self, cart: Cart) -> int:
        return sum(line.qty for line in lines_of(cart))

    @extend_schema_field(MONEY_SCHEMA)
    def get_subtotal(self, cart: Cart) -> str:
        return money_str(self._totals(cart).subtotal)

    @extend_schema_field(MONEY_SCHEMA)
    def get_discount(self, cart: Cart) -> str:
        return money_str(self._totals(cart).discount)

    @extend_schema_field(MONEY_SCHEMA)
    def get_shipping(self, cart: Cart) -> str:
        return money_str(self._totals(cart).shipping)

    @extend_schema_field(MONEY_SCHEMA)
    def get_total(self, cart: Cart) -> str:
        return money_str(self._totals(cart).total)


class CartLineCreateSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=32)
    qty = serializers.IntegerField(min_value=1, max_value=99, default=1)


class CartLineUpdateSerializer(serializers.Serializer):
    qty = serializers.IntegerField(min_value=1, max_value=99)
