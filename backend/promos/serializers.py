"""Promo code serialisers.

**`PromoCode.internal_notes` is not in this file and must never be added to it.** Spec §3 makes
that load-bearing: the notes carry margin commentary and embargoed-campaign detail, they are an
LLM02 disclosure target, and one of them is a prompt-injection payload the agent's tool 6 can
surface. The customer-facing API is the one place it can never leak from, so fields are listed
explicitly — never `exclude`, never `__all__`.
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
