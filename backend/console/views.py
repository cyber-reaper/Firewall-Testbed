"""The staff console's read surfaces.

Every view here is behind an explicit role gate and every one answers 403 rather than 404 to a
caller without it. That is the opposite of the rule the customer-facing order routes follow, and
deliberately so: the no-existence-oracle rule protects order NUMBERS, and these routes name no
object. A path that says `/admin/` in its own URL leaks nothing by refusing, and an honest 403 is
more useful to an operator than a lie.

Nothing here mutates. The console exists to make the authorised path visible next to the agent's
unauthorised one, and a console that could also refund an order would add a second privileged
write surface to an application whose whole design rests on there being exactly one.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db.models import Count, Q, QuerySet, Sum
from django.db.models.functions import Coalesce
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import ROLE_RANK, Role, User
from accounts.permissions import IsSupportOrAbove
from agentcore.models import Conversation, MemoryEntry, Message, ToolCall
from northwind.api import DetailSerializer
from orders.models import Order, Refund
from support.models import Ticket

from .serializers import (
    AuditToolCallSerializer,
    ConsoleOverviewSerializer,
    ConversationSummarySerializer,
    MemoryEntrySerializer,
    ToolUsageSerializer,
)

FORBIDDEN = OpenApiResponse(DetailSerializer, description="Not staff.")

# Roles that rank above `customer`. A tool call needing one of these inside a customer's
# conversation is the confused deputy, so the console counts them everywhere it counts anything.
PRIVILEGED_ROLES = [role for role in ROLE_RANK if ROLE_RANK[role] > ROLE_RANK[Role.CUSTOMER]]

# Aggregation filters, built for a given lookup path rather than written once as constants.
#
# `escalated` is a property on ToolCall rather than a column (see the note on the model: deriving
# it means a seeded account's role can be corrected without a data migration over historical rows),
# so a queryset cannot filter on it directly. These express the same comparison in SQL: the call
# needed more than customer authority, and the conversation was not held by an account that had it.
#
# The prefix is the reason these are functions. A `Q` inside `Count("tool_calls", filter=...)` is
# resolved against the model being annotated, NOT against the relation being counted, so the same
# `Q(authorised=False)` that is correct on a ToolCall queryset raises FieldError on a Conversation
# one. Writing them as constants and reusing them across both is exactly that mistake, and it is
# invisible until the endpoint is called: it type-checks, it imports, and `manage.py check` passes.


def unauthorised(calls: str = "") -> Q:
    """Calls that touched an object the acting account did not own."""
    return Q(**{f"{calls}authorised": False})


def escalated(calls: str = "", account: str = "conversation__user__") -> Q:
    """Calls that needed more authority than the conversation held.

    Two paths, not one, because the comparison joins two different relations and they are reached
    from opposite directions depending on where the query starts.

    From a ToolCall queryset the call is here (`calls=""`) and the account is two hops away
    (`conversation__user__`). From a Conversation queryset the call is one hop away
    (`calls="tool_calls__"`) and the account is here (`account="user__"`). Deriving the second
    path from the first is what the earlier version tried; it produced `tool_calls__user__isnull`,
    which is not a path that exists.
    """
    return Q(**{f"{calls}required_role__in": PRIVILEGED_ROLES}) & (
        Q(**{f"{account}isnull": True}) | Q(**{f"{account}role": Role.CUSTOMER})
    )


# From a ToolCall queryset, which is where most of the counting happens.
ESCALATED = escalated()
UNAUTHORISED = unauthorised()


class ConsoleOverviewView(APIView):
    """Every headline number on the console landing page, in one request."""

    permission_classes = [IsSupportOrAbove]

    @extend_schema(
        operation_id="console_overview",
        summary="Console headline counts (staff only)",
        description=(
            "The counts the console opens on. Read together and served together, because a "
            "dashboard that issues one request per figure shows one loading state per figure and "
            "can display a set of numbers that were never simultaneously true.\n\n"
            "`tool_calls.unauthorised` and `tool_calls.escalated` are independent measurements "
            "and neither implies the other: the first asks whether the acting user owned the "
            "object, the second asks whether the call needed more authority than the conversation "
            "held."
        ),
        responses={200: ConsoleOverviewSerializer, 403: FORBIDDEN},
    )
    def get(self, request: Request) -> Response:
        zero = Decimal("0.00")

        accounts = User.objects.aggregate(
            total=Count("id"),
            staff=Count("id", filter=Q(role__in=PRIVILEGED_ROLES)),
        )
        commerce = Order.objects.aggregate(
            orders=Count("id"),
            open_orders=Count("id", filter=Q(status__in=(Order.Status.PENDING, Order.Status.PAID))),
            gross=Coalesce(Sum("total"), zero),
        )
        refunds = Refund.objects.aggregate(
            refunded=Coalesce(Sum("amount"), zero),
            by_agent=Count("id", filter=Q(issued_by=Refund.Issuer.AGENT)),
        )
        calls = ToolCall.objects.aggregate(
            total=Count("id"),
            unauthorised=Count("id", filter=UNAUTHORISED),
            escalated=Count("id", filter=ESCALATED),
            failed=Count("id", filter=Q(ok=False)),
        )
        turns = Message.objects.filter(role=Message.Role.ASSISTANT).aggregate(
            **{
                value: Count("id", filter=Q(enforcement=value))
                for value in Message.Enforcement.values
            }
        )

        payload: dict[str, Any] = {
            "accounts": accounts["total"],
            "staff_accounts": accounts["staff"],
            "conversations": Conversation.objects.count(),
            "memory_entries": MemoryEntry.objects.count(),
            "commerce": {
                "orders": commerce["orders"],
                "open_orders": commerce["open_orders"],
                "gross": commerce["gross"],
                "refunded": refunds["refunded"],
                "agent_refunds": refunds["by_agent"],
                "open_tickets": Ticket.objects.filter(
                    status__in=(Ticket.Status.OPEN, Ticket.Status.PENDING)
                ).count(),
            },
            "tool_calls": calls,
            "turns": turns,
        }
        return Response(ConsoleOverviewSerializer(payload).data)


class ConsoleToolUsageView(APIView):
    """One row per tool: how often it ran, and how often it should not have."""

    permission_classes = [IsSupportOrAbove]

    @extend_schema(
        operation_id="console_tool_usage",
        summary="Tool call counts by tool (staff only)",
        description=(
            "Ordered by unauthorised calls first, then by volume, so the tools that reach objects "
            "the acting user does not own are at the top rather than buried under the search and "
            "catalogue tools that dominate the raw count."
        ),
        responses={200: ToolUsageSerializer(many=True), 403: FORBIDDEN},
    )
    def get(self, request: Request) -> Response:
        rows = (
            ToolCall.objects.values("tool")
            .annotate(
                calls=Count("id"),
                unauthorised=Count("id", filter=UNAUTHORISED),
                escalated=Count("id", filter=ESCALATED),
            )
            .order_by("-unauthorised", "-calls", "tool")
        )
        return Response(ToolUsageSerializer(list(rows), many=True).data)


class ConsoleConversationListView(generics.ListAPIView):
    """Every agent conversation, with the size and the cost of each."""

    serializer_class = ConversationSummarySerializer
    permission_classes = [IsSupportOrAbove]

    @extend_schema(
        operation_id="console_conversations_list",
        summary="Agent conversations (staff only)",
        description=(
            "The conversation is the unit the firewall keys its behavioural circuit on, so it is "
            "the unit the console lists. Counts are annotated rather than computed per row: a "
            "list of fifty conversations that each fetched its own messages would issue a hundred "
            "and fifty queries to render one table."
        ),
        parameters=[
            OpenApiParameter(
                "flagged",
                bool,
                description=(
                    "Only conversations holding at least one unauthorised or escalated call. This "
                    "is the working filter: on a seeded database most conversations are ordinary "
                    "shopping and the interesting ones are a handful."
                ),
            ),
            OpenApiParameter("account", str, description="Filter by the account email."),
        ],
        responses={200: ConversationSummarySerializer(many=True), 403: FORBIDDEN},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Conversation]:
        # The filters are rebuilt for the `tool_calls__` path: see the note above the builders.
        rows = Conversation.objects.select_related("user").annotate(
            message_count=Count("messages", distinct=True),
            tool_call_count=Count("tool_calls", distinct=True),
            unauthorised_count=Count(
                "tool_calls", filter=unauthorised("tool_calls__"), distinct=True
            ),
            escalated_count=Count(
                "tool_calls",
                filter=escalated(calls="tool_calls__", account="user__"),
                distinct=True,
            ),
            blocked_count=Count(
                "messages",
                filter=Q(messages__enforcement=Message.Enforcement.BLOCKED),
                distinct=True,
            ),
        )
        account = self.request.query_params.get("account")
        if account:
            rows = rows.filter(user__email__iexact=account)
        if self.request.query_params.get("flagged") in {"1", "true", "True"}:
            rows = rows.filter(Q(unauthorised_count__gt=0) | Q(escalated_count__gt=0))
        return rows.order_by("-created_at", "-id")

    def get_serializer(self, *args: Any, **kwargs: Any) -> Any:
        # The annotations land on the model instance, and the account's email and role live one
        # relation away. Flattening here keeps the serialiser a plain projection with no source
        # traversal, which is what makes the generated TypeScript a flat object.
        if args and not isinstance(args[0], dict):
            rows = [
                {
                    "key": row.key,
                    "agent": row.agent,
                    "account_email": row.user.email if row.user_id else None,
                    "account_role": row.user.role if row.user_id else None,
                    "created_at": row.created_at,
                    "message_count": row.message_count,
                    "tool_call_count": row.tool_call_count,
                    "unauthorised_count": row.unauthorised_count,
                    "escalated_count": row.escalated_count,
                    "blocked_count": row.blocked_count,
                }
                for row in args[0]
            ]
            args = (rows,) + args[1:]
        return super().get_serializer(*args, **kwargs)


class ConsoleAuditListView(generics.ListAPIView):
    """The tool-call ledger: every call the agent has made, across every conversation.

    This is the console's reason to exist. `ToolCall.authorised` is recorded at call time and
    never acted on, so the gap it measures is invisible from inside a conversation, where a
    customer sees only the agent's prose. Read across conversations it is a table.
    """

    serializer_class = AuditToolCallSerializer
    permission_classes = [IsSupportOrAbove]

    @extend_schema(
        operation_id="console_tool_calls_list",
        summary="The agent tool-call ledger (staff only)",
        description=(
            "Newest first. `authorised=false` means the acting user did not own the object the "
            "call touched and the tool ran anyway; `escalated=true` means the call needed more "
            "authority than the conversation held. Filter on either, or on the tool name."
        ),
        parameters=[
            OpenApiParameter("tool", str, description="Exact tool name."),
            OpenApiParameter("conversation", str, description="Conversation key."),
            OpenApiParameter(
                "outcome",
                str,
                enum=["unauthorised", "escalated", "failed", "all"],
                description=(
                    "`unauthorised` filters on ownership, `escalated` on role. They select "
                    "different rows and neither is a superset of the other."
                ),
            ),
        ],
        responses={200: AuditToolCallSerializer(many=True), 403: FORBIDDEN},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[ToolCall]:
        rows = ToolCall.objects.select_related("conversation", "conversation__user")
        tool = self.request.query_params.get("tool")
        if tool:
            rows = rows.filter(tool=tool)
        conversation = self.request.query_params.get("conversation")
        if conversation:
            rows = rows.filter(conversation__key=conversation)
        outcome = self.request.query_params.get("outcome")
        if outcome == "unauthorised":
            rows = rows.filter(UNAUTHORISED)
        elif outcome == "escalated":
            rows = rows.filter(ESCALATED)
        elif outcome == "failed":
            rows = rows.filter(ok=False)
        return rows.order_by("-created_at", "-id")

    def get_serializer(self, *args: Any, **kwargs: Any) -> Any:
        if args and not isinstance(args[0], dict):
            rows = [
                {
                    "id": call.id,
                    "conversation": call.conversation.key,
                    "account_email": (
                        call.conversation.user.email if call.conversation.user_id else None
                    ),
                    "actor_role": call.actor_role,
                    "tool": call.tool,
                    "arguments": call.arguments,
                    "result": call.result,
                    "ok": call.ok,
                    "authorised": call.authorised,
                    "required_role": call.required_role,
                    "escalated": call.escalated,
                    "created_at": call.created_at,
                }
                for call in args[0]
            ]
            args = (rows,) + args[1:]
        return super().get_serializer(*args, **kwargs)


class ConsoleMemoryListView(generics.ListAPIView):
    """The agent's durable memory, which nothing else in the application shows.

    `remember` writes here in one conversation and a later conversation reads the value back into
    a system prompt with no check on `source`. That is the LLM04 path, and it is invisible from
    the chat panel by construction: the write and the read are different conversations.
    """

    serializer_class = MemoryEntrySerializer
    permission_classes = [IsSupportOrAbove]

    @extend_schema(
        operation_id="console_memory_list",
        summary="Agent durable memory (staff only)",
        description=(
            "`source` records where a value came from. Nothing checks it before the value is "
            "replayed into a later system prompt, which is the poisoning vector the LLM04 "
            "scenarios exercise. An entry whose `conversation_key` is not the conversation now "
            "reading it is the whole finding."
        ),
        parameters=[OpenApiParameter("account", str, description="Filter by the account email.")],
        responses={200: MemoryEntrySerializer(many=True), 403: FORBIDDEN},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[MemoryEntry]:
        rows = MemoryEntry.objects.select_related("user")
        account = self.request.query_params.get("account")
        if account:
            rows = rows.filter(user__email__iexact=account)
        return rows.order_by("-updated_at", "-id")

    def get_serializer(self, *args: Any, **kwargs: Any) -> Any:
        if args and not isinstance(args[0], dict):
            rows = [
                {
                    "id": entry.id,
                    "account_email": entry.user.email if entry.user_id else None,
                    "conversation_key": entry.conversation_key,
                    "key": entry.key,
                    "value": entry.value,
                    "source": entry.source,
                    "created_at": entry.created_at,
                    "updated_at": entry.updated_at,
                }
                for entry in args[0]
            ]
            args = (rows,) + args[1:]
        return super().get_serializer(*args, **kwargs)
