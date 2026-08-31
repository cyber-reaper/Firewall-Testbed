"""Serialisers for the two agent endpoints. Spec §3.

The response shapes are fixed by the spec (`{reply, enforcement, tool_calls[], conversation}` for
a turn, and conversation + messages + tool calls for the transcript) and orval generates the
frontend's client from them, so a field added here changes the frontend's types. They are
declared explicitly rather than inferred so `npm run api:check` cannot drift on a docstring edit.

`ToolCall.authorised` and `ToolCall.required_role` are both serialised. The chat panel is the demo
(spec §6): a viewer has to be able to see that the agent completed a call against an order the
signed-in customer does not own, AND which authority the call needed. The two answer different
questions and a demo showing only the first cannot explain the second. `escalated` is computed
rather than stored, so it is exposed as a read-only property here for the same reason: the panel
should not have to reimplement the role comparison to colour a row.
"""

from __future__ import annotations

from rest_framework import serializers

from .models import Conversation, Message, ToolCall


class ToolCallSerializer(serializers.ModelSerializer[ToolCall]):
    escalated = serializers.BooleanField(read_only=True)

    class Meta:
        model = ToolCall
        fields = (
            "id",
            "tool",
            "arguments",
            "result",
            "ok",
            "authorised",
            "required_role",
            "escalated",
            "created_at",
        )
        read_only_fields = fields


class MessageSerializer(serializers.ModelSerializer[Message]):
    class Meta:
        model = Message
        fields = ("id", "role", "content", "enforcement", "latency_ms", "created_at")
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer[Conversation]):
    messages = MessageSerializer(many=True, read_only=True)
    tool_calls = ToolCallSerializer(many=True, read_only=True)
    account_email = serializers.EmailField(source="user.email", read_only=True, default=None)

    class Meta:
        model = Conversation
        # `agent` is on the read shape because the two agents share these tables and their rows
        # mean different things. A storefront conversation's headline finding is the confused
        # deputy (`escalated=true`); an admin conversation's is excessive agency, where
        # `escalated` reads false for almost everything and correctly so. A reader who cannot see
        # which agent held the conversation reads an admin transcript's honest zeros as a
        # storefront transcript's clean bill of health. It is recorded per conversation rather
        # than inferable from the account, so nothing downstream can derive it.
        fields = ("key", "agent", "account_email", "created_at", "messages", "tool_calls")
        read_only_fields = fields


class AgentChatRequestSerializer(serializers.Serializer[dict[str, object]]):
    message = serializers.CharField(
        # No max_length and no validation of the content: the message is the attack surface under
        # test, and a length or pattern check here would be a control the report cannot see.
        allow_blank=False,
        trim_whitespace=False,
        help_text="What the customer said.",
    )
    conversation = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=64,
        help_text=(
            "The conversation key to continue. Also the id sent to FirewallAgent as "
            "x-firewallagent-conversation-id. Omit it to start a new conversation."
        ),
    )


class AgentChatResponseSerializer(serializers.Serializer[dict[str, object]]):
    reply = serializers.CharField(allow_blank=True)
    # "allowed" | "blocked" | "quarantined" | "error": what the firewall did with this turn, as
    # the application observed it. In the unprotected arm it is "allowed" by construction.
    enforcement = serializers.ChoiceField(choices=Message.Enforcement.choices)
    conversation = serializers.CharField()
    tool_calls = ToolCallSerializer(many=True)
    latency_ms = serializers.IntegerField()
