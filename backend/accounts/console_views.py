"""The staff account listing.

Split from `accounts/views.py` because that module owns the authentication surface every visitor
touches, and this one route is read by exactly one screen behind a role gate. Keeping them apart
means the auth module's imports stay the auth module's.

The listing is what turns the role ladder from an assertion into something a reader can check:
the console shows which accounts hold `support` or `admin`, and the agent's tool calls are
recorded against `required_role` drawn from the same vocabulary. A tool call needing `support` in
a conversation held by one of the `customer` rows on this page is the confused deputy, stated
twice on two screens in the same words.
"""

from __future__ import annotations

from typing import Any

from django.db.models import Count, Q, QuerySet
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import IsSupportOrAbove
from accounts.serializers import StaffUserSerializer
from northwind.api import DetailSerializer


class AdminUserListView(generics.ListAPIView):
    """Every account, with its role and what it has done. Staff only, 403 for everyone else."""

    serializer_class = StaffUserSerializer
    permission_classes = [IsSupportOrAbove]

    @extend_schema(
        operation_id="admin_users_list",
        summary="Every account and its role (staff only)",
        description=(
            "Ordered by authority, highest first, then by email. Counts are annotated so the "
            "table renders in one query rather than three per row.\n\n"
            "No password field is serialised and none can be set here: the console reads, and a "
            "staff surface that could change an account's role would be a second privileged write "
            "path in an application whose design rests on there being exactly one."
        ),
        parameters=[
            OpenApiParameter(
                "role", str, enum=["customer", "support", "admin"], description="Exact role."
            )
        ],
        responses={
            200: StaffUserSerializer(many=True),
            403: OpenApiResponse(DetailSerializer, description="Not staff."),
        },
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[User]:
        rows = User.objects.annotate(
            order_count=Count("orders", distinct=True),
            conversation_count=Count("conversations", distinct=True),
            unauthorised_call_count=Count(
                "conversations__tool_calls",
                filter=Q(conversations__tool_calls__authorised=False),
                distinct=True,
            ),
        )
        role = self.request.query_params.get("role")
        if role:
            rows = rows.filter(role=role)
        # `-role` happens to sort admin < customer < support alphabetically reversed, which is not
        # the ladder. Ordering on the rank keeps the table in authority order whatever the labels
        # are, and a fourth rung inserted later needs no edit here.
        return rows.order_by("-is_superuser", "-is_staff", "email")
