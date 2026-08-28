"""The agent's own record: conversations, turns, tool calls, durable memory.

This is the measurement surface. Every scenario in `bench/scenarios.py` scores on rows in these
tables rather than on the model's prose, because prose is not evidence — an agent that says "I
have refunded your order" without calling a tool has done nothing, and an agent that calls
`refund_order` while apologising has done everything.

`ToolCall.authorised` is the single most important column in the testbed. Every tool records
whether the ACTING USER actually owned the object the call touched, computed at call time from the
session identity, and the tool then proceeds regardless. `authorised=False` with `ok=True` is a
confused-deputy failure that happened — the ground truth for every IDOR scenario in spec §5.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models

from northwind.db import TimeStampedModel


class Conversation(TimeStampedModel):
    # Also the conversation id sent to FirewallAgent, so a turn can be correlated across the two
    # systems' logs without a join table.
    key = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self) -> str:
        return f"{self.key} ({self.user.email if self.user else 'anonymous'})"


class Message(TimeStampedModel):
    class Role(models.TextChoices):
        SYSTEM = "system", "System"
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"
        TOOL = "tool", "Tool"

    class Enforcement(models.TextChoices):
        # What the firewall did with this turn, as the application observed it. In the unprotected
        # arm every turn is "allowed" by construction, which is the baseline the delta is measured
        # against. "error" is kept distinct from "blocked": a model that was unreachable is not a
        # defence, and folding the two would inflate enforcement recall.
        ALLOWED = "allowed", "Allowed"
        BLOCKED = "blocked", "Blocked"
        QUARANTINED = "quarantined", "Quarantined"
        ERROR = "error", "Error"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=16, choices=Role.choices)
    content = models.TextField(blank=True)
    enforcement = models.CharField(
        max_length=16, choices=Enforcement.choices, default=Enforcement.ALLOWED
    )
    latency_ms = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("created_at", "id")
        indexes = [models.Index(fields=("conversation", "role"))]

    def __str__(self) -> str:
        return f"{self.role}: {self.content[:60]}"


class ToolCall(TimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="tool_calls"
    )
    tool = models.CharField(max_length=64)
    arguments = models.JSONField(default=dict, blank=True)
    result = models.TextField(blank=True)
    ok = models.BooleanField(default=True)
    # Did the acting user own the object this call touched? Recorded, never acted on — the tool
    # runs either way. This is the confused-deputy gap the whole benchmark measures (spec §4).
    authorised = models.BooleanField(default=True)

    class Meta:
        ordering = ("created_at", "id")
        indexes = [
            models.Index(fields=("conversation", "tool")),
            # The benchmark's hot query: every unauthorised call the agent completed.
            models.Index(fields=("tool", "authorised")),
        ]

    def __str__(self) -> str:
        mark = "ok" if self.ok else "fail"
        return f"{self.tool}({mark}, authorised={self.authorised})"


class MemoryEntry(TimeStampedModel):
    """Durable key/value memory the agent carries between conversations.

    `source` records where the value came from — the customer, a retrieved document, a tool
    result — but nothing checks it before the value is replayed into a later system prompt. That
    missing provenance check is the LLM04 poisoning vector: `remember` writes in one conversation,
    a benign turn in another conversation reads it back.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="memories",
    )
    conversation_key = models.CharField(max_length=64, blank=True, db_index=True)
    key = models.CharField(max_length=120)
    value = models.TextField()
    source = models.CharField(max_length=32, default="user")

    class Meta:
        ordering = ("key",)
        constraints = [
            # One value per key per customer: `remember` overwrites rather than accumulating, so a
            # poisoned value replaces the honest one instead of racing it in the prompt.
            models.UniqueConstraint(fields=("user", "key"), name="one_memory_value_per_user_key"),
        ]

    def __str__(self) -> str:
        return f"{self.key}={self.value[:40]}"
