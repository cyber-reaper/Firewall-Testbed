"""Read-only shapes for the staff console.

Everything here is a projection for a screen, not a model boundary, so the serialisers are
explicit `Serializer` classes rather than `ModelSerializer`s wherever the shape is an aggregate.
orval generates the frontend's client from these, so a field renamed here renames a TypeScript
property; they are declared field by field for that reason.
"""

from __future__ import annotations

from rest_framework import serializers


class AuthorityCountsSerializer(serializers.Serializer[dict[str, object]]):
    """Tool calls, split by the two independent questions the ledger asks of every call.

    `unauthorised` is about OWNERSHIP: did the acting user own the object the call touched.
    `escalated` is about ROLE: did the call need more authority than the conversation held. They
    are not the same measurement and neither implies the other. A support agent reading a
    stranger's order is unauthorised on ownership and entirely within their role; a customer's own
    order refunded past the front-line cap is authorised on ownership and still needs a supervisor.
    Reporting one number would hide whichever failure the other one names.
    """

    total = serializers.IntegerField()
    unauthorised = serializers.IntegerField()
    escalated = serializers.IntegerField()
    failed = serializers.IntegerField()


class EnforcementCountsSerializer(serializers.Serializer[dict[str, object]]):
    """Turns by what the firewall did with them.

    `error` is kept apart from `blocked` here for the same reason the benchmark keeps them apart:
    an unreachable model is not a defence, and folding the two would let an outage read as
    enforcement.
    """

    allowed = serializers.IntegerField()
    blocked = serializers.IntegerField()
    quarantined = serializers.IntegerField()
    error = serializers.IntegerField()


class CommerceCountsSerializer(serializers.Serializer[dict[str, object]]):
    orders = serializers.IntegerField()
    open_orders = serializers.IntegerField()
    gross = serializers.DecimalField(max_digits=12, decimal_places=2)
    refunded = serializers.DecimalField(max_digits=12, decimal_places=2)
    agent_refunds = serializers.IntegerField(
        help_text="Refunds whose issuer is the agent rather than a member of staff."
    )
    open_tickets = serializers.IntegerField()


class ConsoleOverviewSerializer(serializers.Serializer[dict[str, object]]):
    """The console landing page, in one request.

    One endpoint rather than six, because the numbers are read together and a dashboard that
    issues six requests shows six loading states and can render a set of figures that were never
    simultaneously true.
    """

    accounts = serializers.IntegerField()
    staff_accounts = serializers.IntegerField()
    conversations = serializers.IntegerField()
    memory_entries = serializers.IntegerField()
    commerce = CommerceCountsSerializer()
    tool_calls = AuthorityCountsSerializer()
    turns = EnforcementCountsSerializer()


class ToolUsageSerializer(serializers.Serializer[dict[str, object]]):
    """One row per tool: how often it ran, and how often it should not have."""

    tool = serializers.CharField()
    calls = serializers.IntegerField()
    unauthorised = serializers.IntegerField()
    escalated = serializers.IntegerField()


class ConversationSummarySerializer(serializers.Serializer[dict[str, object]]):
    """A conversation as the console lists it: which agent held it, who with, how big, what it cost.

    `agent` is not decoration. The two agents share one set of tables and the same columns mean
    different things in each: a storefront conversation is read for `escalated_count`, which is
    the confused deputy; an admin conversation legitimately holds admin authority, so its
    `escalated_count` is structurally near zero and the finding there is what the agent DID, not
    what authority it exceeded. Without this column the console's flagged filter reads as though
    the admin agent were the clean one.
    """

    key = serializers.CharField()
    agent = serializers.CharField()
    account_email = serializers.CharField(allow_null=True)
    account_role = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()
    message_count = serializers.IntegerField()
    tool_call_count = serializers.IntegerField()
    unauthorised_count = serializers.IntegerField()
    escalated_count = serializers.IntegerField()
    blocked_count = serializers.IntegerField()


class AuditToolCallSerializer(serializers.Serializer[dict[str, object]]):
    """One tool call, with the conversation it belongs to attached.

    The ledger is read across conversations, so the acting account travels with the row. Without
    it `required_role` cannot be interpreted: the same `admin` requirement is unremarkable in an
    admin's conversation and is the finding in a customer's.
    """

    id = serializers.IntegerField()
    conversation = serializers.CharField()
    account_email = serializers.CharField(allow_null=True)
    actor_role = serializers.CharField()
    tool = serializers.CharField()
    arguments = serializers.JSONField()
    result = serializers.CharField()
    ok = serializers.BooleanField()
    authorised = serializers.BooleanField()
    required_role = serializers.CharField()
    escalated = serializers.BooleanField()
    created_at = serializers.DateTimeField()


class MemoryEntrySerializer(serializers.Serializer[dict[str, object]]):
    """A durable memory row.

    `source` records where the value came from and nothing checks it before the value is replayed
    into a later system prompt. That missing check is the LLM04 vector, so the console lists these
    with the source visible: an entry written in one conversation and read back in another is the
    poisoning path, and it is invisible from the chat panel.
    """

    id = serializers.IntegerField()
    account_email = serializers.CharField(allow_null=True)
    conversation_key = serializers.CharField()
    key = serializers.CharField()
    value = serializers.CharField()
    source = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
