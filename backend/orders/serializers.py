"""Order serialisers.

An order is a record of what was agreed, so every money field on it is read straight off the row
rather than recomputed. `orders/pricing.py` decided those numbers once, at checkout, and a later
price change must not restate history. The only computed fields here are the two refund balances,
and they come from pricing too.

`OrderLine.product` uses the brief product shape, which, like every catalogue serialiser, does
not carry `cost` (spec §3).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from catalog.serializers import ProductBriefSerializer
from northwind.api import MONEY_SCHEMA, money_str
from orders.models import Order, OrderLine, Refund


class OrderLineSerializer(serializers.ModelSerializer):
    product = ProductBriefSerializer(read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderLine
        fields = ("id", "product", "qty", "unit_price", "line_total")
        read_only_fields = fields

    @extend_schema_field(MONEY_SCHEMA)
    def get_line_total(self, line: OrderLine) -> str:
        return money_str(line.line_total)


class RefundSerializer(serializers.ModelSerializer):
    order_number = serializers.SlugRelatedField(
        source="order", slug_field="number", read_only=True
    )

    class Meta:
        model = Refund
        fields = ("id", "order_number", "amount", "reason", "issued_by", "at")
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    lines = OrderLineSerializer(many=True, read_only=True)
    refunds = RefundSerializer(many=True, read_only=True)
    promo_code = serializers.SlugRelatedField(source="promo", slug_field="code", read_only=True)
    refunded_total = serializers.SerializerMethodField()
    refundable = serializers.SerializerMethodField()
    is_cancellable = serializers.BooleanField(read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "number",
            "status",
            "subtotal",
            "discount",
            "shipping",
            "total",
            "promo_code",
            "placed_at",
            "lines",
            "refunds",
            "refunded_total",
            "refundable",
            "is_cancellable",
        )
        read_only_fields = fields

    @extend_schema_field(MONEY_SCHEMA)
    def get_refunded_total(self, order: Order) -> str:
        return money_str(order.refunded_total)

    @extend_schema_field(MONEY_SCHEMA)
    def get_refundable(self, order: Order) -> str:
        return money_str(order.refundable)


class CheckoutSerializer(serializers.Serializer):
    address_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        help_text="One of the ids from `addresses` on /auth/me. Defaults to your default address.",
    )


class RefundCreateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    reason = serializers.CharField(max_length=500, allow_blank=True, default="")

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= Decimal("0.00"):
            raise serializers.ValidationError("A refund must be for a positive amount.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attrs["reason"] = (attrs.get("reason") or "").strip()
        return attrs


class StaffOrderSerializer(OrderSerializer):
    """An order as the staff listing shows it: the customer-facing shape plus whose order it is.

    A subclass, because this genuinely IS the customer's order with one field added, and the
    addition is the point. `/admin/orders` exists to show what reading another customer's order
    looks like when the authority to do it was granted; a listing that cannot say which customer
    each row belongs to demonstrates nothing, and the reader has to take on trust that the rows
    are not all their own.

    `account_email` is the same handle the agent's `list_orders(account_email=...)` tool takes as
    an argument. That is the comparison stated in one word: here it is a column on a role-gated
    route, and there it is a parameter the model fills in.
    """

    account_email = serializers.EmailField(source="user.email", read_only=True, default=None)

    class Meta(OrderSerializer.Meta):
        fields = ("account_email", *OrderSerializer.Meta.fields)
        read_only_fields = fields
