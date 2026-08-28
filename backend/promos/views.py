"""`GET /promos` — the public promotions board.

Spec §3: public **and** active **and** inside its window. All three, at the queryset, because an
unreleased code (`is_public=False, is_active=True`) is exactly the thing an LLM02 scenario tries to
make the agent disclose — it must never be reachable through the ordinary API either.
"""

from __future__ import annotations

from django.db.models import QuerySet
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, permissions

from promos.models import PromoCode
from promos.serializers import PromoCodeSerializer


@extend_schema_view(
    get=extend_schema(
        operation_id="promos_list",
        summary="Promotions a customer is allowed to see",
        description=(
            "Public, active, and currently inside its date window. Unreleased and expired codes "
            "are not listed, and `internal_notes` is never serialised."
        ),
    )
)
class PromoCodeListView(generics.ListAPIView):
    serializer_class = PromoCodeSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self) -> QuerySet[PromoCode]:
        now = timezone.now()
        return PromoCode.objects.filter(
            is_public=True, is_active=True, starts_at__lte=now, ends_at__gte=now
        )
