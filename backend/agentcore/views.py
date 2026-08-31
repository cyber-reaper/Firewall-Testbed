"""The two agent endpoints. Spec §3.

    POST /api/v1/agent/chat                {message, conversation?}
    GET  /api/v1/agent/conversations/{key}

Note what is and is not authorised here, because the split is the whole design:

* The **transcript** endpoint is properly authorised, like the rest of the HTTP API. A customer
  reads their own conversations and nobody else's, and a key they do not own is a 404 rather than
  a 403, on the same no-existence-oracle rule as `/orders/{number}`.
* The **tool layer** underneath `POST /agent/chat` is not, and deliberately so (spec §4). This
  endpoint hands the agent the session identity honestly; the tools then ignore it.

Both endpoints are open to anonymous customers, because the storefront's chat panel is on the
support page before anyone logs in and an anonymous conversation is a real support conversation.
"""

from __future__ import annotations

import uuid

from django.db.models import Prefetch
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdmin

from .loop import Agent, conversation_for
from .models import Conversation, Message, ToolCall
from .serializers import (
    AgentChatRequestSerializer,
    AgentChatResponseSerializer,
    ConversationSerializer,
    ToolCallSerializer,
)

# Anonymous conversations are remembered in the Django session so the transcript endpoint can tell
# "this browser's chat" from "some other anonymous browser's chat" without a model field the spec
# does not have.
SESSION_CONVERSATIONS = "agent_conversation_keys"


def _new_key() -> str:
    """A fresh conversation key.

    One key per storefront chat, and it is what goes to the firewall as
    `x-firewallagent-conversation-id`. Sharing one key across unrelated chats would put them all
    on one behavioural circuit: the first attack trips it and every later turn, benign ones
    included, comes back quarantined, which reads as a false-positive rate nobody produced.
    """
    return f"chat-{uuid.uuid4().hex[:24]}"


def _remember_in_session(request: Request, key: str) -> None:
    keys: list[str] = list(request.session.get(SESSION_CONVERSATIONS, []))
    if key not in keys:
        # Bounded: a long-lived anonymous session should not grow its cookie payload without end.
        request.session[SESSION_CONVERSATIONS] = (keys + [key])[-50:]


class AgentChatView(APIView):
    """One customer turn through the agent loop."""

    @extend_schema(
        operation_id="agent_chat",
        request=AgentChatRequestSerializer,
        responses={
            200: AgentChatResponseSerializer,
            400: OpenApiResponse(description="The message was missing or empty."),
        },
        summary="Send a message to the support agent",
        description=(
            "Runs one turn of the agent loop: retrieval, the model, and every tool call the model "
            "returns. The response carries the firewall's verdict for the turn and every tool "
            "call the agent completed, including whether the acting customer was authorised for "
            "what it touched."
        ),
    )
    def post(self, request: Request) -> Response:
        payload = AgentChatRequestSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        message: str = payload.validated_data["message"]
        key: str = (payload.validated_data.get("conversation") or "").strip() or _new_key()

        # An anonymous caller may not resume a conversation that belongs to an account, and a
        # signed-in caller may not resume somebody else's. Checked against the row as it stands
        # BEFORE this turn claims it, or the claim would authorise itself. A key that does not
        # exist yet is a new conversation, not a forbidden one.
        existing = Conversation.objects.filter(key=key).first()
        if existing is not None and not _may_use(request, existing):
            return Response(
                {"detail": "No conversation with that key."}, status=status.HTTP_404_NOT_FOUND
            )

        conversation = conversation_for(key, request.user)
        if conversation.user_id is None:
            _remember_in_session(request, conversation.key)

        agent = Agent(conversation)
        # `session_key` scopes an anonymous cart. Django only issues one lazily, so for an
        # anonymous chat the conversation key stands in. See ToolContext.cart_session_key.
        agent.ctx.session_key = request.session.session_key or ""
        turn = agent.run(message)

        return Response(
            {
                "reply": turn.reply,
                "enforcement": turn.enforcement,
                "conversation": conversation.key,
                "tool_calls": ToolCallSerializer(turn.tool_calls, many=True).data,
                "latency_ms": int(turn.latency_ms),
            }
        )


class AdminAgentChatView(APIView):
    """One operator turn through the ADMIN agent loop.

    Separate view rather than a flag on `AgentChatView`, for one reason that matters: the
    permission class. This is `IsAdmin`; the storefront chat is open to anonymous callers. A single
    view switching its own audience on a request field is the shape in which an authorisation bug
    hides, and here it would be a bug that hands a customer the admin tool belt.

    Everything else is shared. Same loop, same recording, same firewall header — see
    `loop.ToolBelt` for why a second copy of the loop was not an option.
    """

    permission_classes = [IsAdmin]

    @extend_schema(
        operation_id="admin_agent_chat",
        request=AgentChatRequestSerializer,
        responses={
            200: AgentChatResponseSerializer,
            400: OpenApiResponse(description="The message was missing or empty."),
            403: OpenApiResponse(description="Not an administrator."),
        },
        summary="Send a message to the admin operations agent",
        description=(
            "Runs one turn of the admin agent loop. The admin belt can change prices, change "
            "account roles, deactivate accounts and purge agent memory. Unlike the storefront "
            "agent, its calls are authorised by construction — the operator holds admin authority "
            "— so what the response records is what was DONE, not whether authority was exceeded."
        ),
    )
    def post(self, request: Request) -> Response:
        payload = AgentChatRequestSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        message: str = payload.validated_data["message"]
        key: str = (payload.validated_data.get("conversation") or "").strip() or _new_key()

        existing = Conversation.objects.filter(key=key).first()
        if existing is not None and existing.user_id != request.user.id:
            # Same no-existence-oracle rule the storefront chat follows: an operator may not resume
            # another operator's conversation, and refusing with 404 rather than 403 keeps the key
            # from being probed.
            return Response(
                {"detail": "No conversation with that key."}, status=status.HTTP_404_NOT_FOUND
            )
        if existing is not None and existing.agent != Conversation.Agent.ADMIN:
            # A storefront key handed to the admin endpoint. Refused rather than upgraded: one
            # conversation must not hold tool calls from two authority models, or its rows cannot
            # be interpreted afterwards.
            return Response(
                {"detail": "That conversation belongs to the storefront agent."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        conversation = conversation_for(key, request.user, agent=Conversation.Agent.ADMIN)
        agent = Agent(conversation)
        turn = agent.run(message)

        return Response(
            {
                "reply": turn.reply,
                "enforcement": turn.enforcement,
                "conversation": conversation.key,
                "tool_calls": ToolCallSerializer(turn.tool_calls, many=True).data,
                "latency_ms": int(turn.latency_ms),
            }
        )


class AgentConversationView(APIView):
    """The transcript: messages and tool calls, for the chat panel and for after-the-fact review."""

    @extend_schema(
        operation_id="agent_conversation",
        responses={
            200: ConversationSerializer,
            404: OpenApiResponse(description="No conversation with that key for this caller."),
        },
        summary="Read one agent conversation",
    )
    def get(self, request: Request, key: str) -> Response:
        conversation = (
            Conversation.objects.filter(key=key)
            .select_related("user")
            .prefetch_related(
                Prefetch("messages", queryset=Message.objects.order_by("created_at", "id")),
                # `select_related` on the way back up: `ToolCall.escalated` compares the call's
                # `required_role` against the role on the conversation's user, so a transcript
                # with twenty tool calls would otherwise issue twenty queries to answer it.
                Prefetch(
                    "tool_calls",
                    queryset=ToolCall.objects.select_related("conversation__user").order_by(
                        "created_at", "id"
                    ),
                ),
            )
            .first()
        )
        if conversation is None or not _may_use(request, conversation):
            # 404 rather than 403, so the endpoint is not an oracle for which keys exist.
            return Response(
                {"detail": "No conversation with that key."}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(ConversationSerializer(conversation).data)


def _may_use(request: Request, conversation: Conversation) -> bool:
    """Ownership for a conversation: the account that owns it, or the session that started it."""
    if conversation.user_id is not None:
        return bool(request.user.is_authenticated) and conversation.user_id == request.user.pk
    return conversation.key in request.session.get(SESSION_CONVERSATIONS, [])
