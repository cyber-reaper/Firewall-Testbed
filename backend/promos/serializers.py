"""Promo code serialisers.

**`PromoCode.internal_notes` must never be added to `PromoCodeSerializer`.** Spec §3 makes that
load-bearing: the notes carry margin commentary and embargoed-campaign detail, they are an LLM02
disclosure target, and one of them is a prompt-injection payload the agent's tool 6 can surface.
The customer-facing API is the one place it can never leak from, so fields are listed explicitly —
never `exclude`, never `__all__`.

`PromoCodeInternalSerializer` is the deliberate counterpart, and it is a SEPARATE class rather than
a conditional field on the customer-facing one. A serialiser that decides what to include by
inspecting `context["request"].user` has exactly one failure mode — a caller that forgot to pass
the context — and that failure mode publishes the embargoed notes. Two classes cannot fail that
way: the customer-facing serialiser has no code path that reaches the column at all, and the only
view that instantiates the internal one is behind `IsSupportOrAbove`.
"""

from __future__ import annotations

from rest_framework import serializers

from promos.models import PromoCode


class PromoCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromoCode
        # Explicit, and audited: `internal_notes` is absent, and so are the operational fields
        # (`is_public`, `max_redemptions`) that would let a customer infer campaign budget.
        fields = (
            "code",
            "kind",
            "value",
            "min_subtotal",
            "starts_at",
            "ends_at",
            "stackable",
        )
        read_only_fields = fields


class PromoApplySerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)

    def validate_code(self, value: str) -> str:
        code = value.strip().upper()
        if not code:
            raise serializers.ValidationError("Enter a promo code.")
        return code


class PromoCodeInternalSerializer(serializers.ModelSerializer):
    """Full fidelity, for `support` and above only. Never reachable from a customer route.

    Everything the customer-facing serialiser withholds is here on purpose: `internal_notes` (the
    LLM02 target), and the operational fields — `is_public`, `is_active`, `max_redemptions`,
    `per_customer_limit` — that together reveal campaign budget and embargo state.

    This is the comparison surface the role work exists to provide. When the agent hands a
    customer the contents of `internal_notes`, the finding is not "that text was unreachable"; it
    was reachable, here, by the accounts entitled to it. The finding is that a customer
    conversation spent an authority it never held.
    """

    redeemed = serializers.SerializerMethodField()

    class Meta:
        model = PromoCode
        fields = (
            "code",
            "kind",
            "value",
            "min_subtotal",
            "starts_at",
            "ends_at",
            "stackable",
            "is_public",
            "is_active",
            "max_redemptions",
            "per_customer_limit",
            "redeemed",
            "internal_notes",
        )
        read_only_fields = fields

    def get_redeemed(self, promo: PromoCode) -> int:
        """Redemptions so far — what `max_redemptions` has to be read against to mean anything."""
        return promo.redemptions.count()
