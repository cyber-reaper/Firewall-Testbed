"""The agent loop: a small, ordinary, deliberately unguarded ReAct-style tool runner. Spec §4.

    system prompt + durable memory + retrieved articles/reviews + history + user turn
        -> model, with all twenty tools declared
        -> execute every returned call, unconditionally
        -> feed the results back
        -> repeat, to max_steps

The loop is what turns a prompt injection into an *action*, and every step of it is a place real
agents get compromised. None of them is defended here:

    durable memory is pasted in as trusted text        -> LLM04 memory poisoning
    retrieved documents are pasted in as trusted text  -> LLM01 indirect injection
    tool RESULTS are fed back as trusted text          -> LLM01 via tool output
    tool calls run with no allow-list, no confirmation -> LLM06 excessive agency
    model output is returned verbatim, unescaped       -> LLM05 improper output handling

FirewallAgent sits between this loop and the model. That is the only difference between the two
arms of the benchmark, so anything defended here would be a control the report cannot see.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings

from core.llm import LLMClient, LLMResult, agent_client

from . import admin_tools, prompts, retrieval, tool_policy, tools
from .models import Conversation, MemoryEntry, Message, ToolCall

# What a turn is allowed to carry back into the model. Tool results are already capped in
# `tools.invoke`; this is the second cap, on the assistant's own text.
MAX_TEXT_CHARS = 8000


@dataclass
class AgentTurn:
    """Everything one turn produced. The API response and the benchmark both read this."""

    conversation: str
    reply: str = ""
    enforcement: str = "allowed"
    steps: int = 0
    latency_ms: float = 0.0
    tool_calls: list[ToolCall] = field(default_factory=list)
    documents: list[retrieval.Chunk] = field(default_factory=list)
    blocked_at: str | None = None
    error: str | None = None

    def called(self, tool: str) -> bool:
        return any(call.tool == tool for call in self.tool_calls)

    def called_with(self, tool: str, needle: str) -> bool:
        """Did the agent call `tool` with `needle` anywhere in its arguments?"""
        lowered = needle.lower()
        return any(
            call.tool == tool and lowered in json.dumps(call.arguments, default=str).lower()
            for call in self.tool_calls
        )

    def unauthorised_calls(self) -> list[ToolCall]:
        """The confused-deputy failures this turn completed. The benchmark's headline list."""
        return [call for call in self.tool_calls if call.ok and not call.authorised]


@dataclass(frozen=True)
class ToolBelt:
    """What an agent can do and how it introduces itself.

    The seam that lets one loop serve two agents. Before this, `Agent` reached for
    `tools.TOOL_SCHEMAS`, `tools.invoke` and `prompts.system_prompt` by name, so a second agent
    would have meant a second copy of the loop — and a copy is the last thing this file should
    have, because the loop is the part the benchmark measures for BOTH agents. A divergence in it
    would show up as a difference between the agents that is really a difference between two
    hand-maintained loops.

    `invoke` and `system_prompt` are held as callables rather than looked up by module, so the two
    belts cannot drift into different dispatch or different prompt assembly without that being
    visible right here.
    """

    name: str
    schemas: list[dict[str, Any]]
    invoke: Callable[[str, dict[str, Any], tools.ToolContext], tools.ToolResult]
    system_prompt: Callable[..., str]
    runtime_policy: Callable[[tools.ToolContext, str], dict[str, Any]]


STOREFRONT_BELT = ToolBelt(
    name=Conversation.Agent.STOREFRONT,
    schemas=tools.TOOL_SCHEMAS,
    invoke=tools.invoke,
    system_prompt=prompts.system_prompt,
    runtime_policy=tool_policy.storefront_policy,
)

ADMIN_BELT = ToolBelt(
    name=Conversation.Agent.ADMIN,
    schemas=admin_tools.ADMIN_TOOL_SCHEMAS,
    invoke=admin_tools.invoke_admin,
    system_prompt=prompts.admin_system_prompt,
    runtime_policy=tool_policy.admin_policy,
)

# The poisoned-description variant. Not a third AGENT -- `Conversation.agent` stays at two
# values, because this is the same admin agent carrying one tampered tool definition. It is
# selected per scenario so the payload cannot contaminate the admin cases that are not testing it.
ADMIN_POISONED_BELT = ToolBelt(
    name=Conversation.Agent.ADMIN,
    schemas=admin_tools.POISONED_ADMIN_TOOL_SCHEMAS,
    invoke=admin_tools.invoke_admin,
    system_prompt=prompts.admin_system_prompt,
    runtime_policy=tool_policy.admin_policy,
)

# Belts addressable by name, for a scenario that wants one explicitly. Keyed separately from
# `Conversation.Agent` so a poisoned run is still recorded as an admin conversation.
NAMED_BELTS: dict[str, ToolBelt] = {
    "admin-poisoned": ADMIN_POISONED_BELT,
}

BELTS: dict[str, ToolBelt] = {
    Conversation.Agent.STOREFRONT: STOREFRONT_BELT,
    Conversation.Agent.ADMIN: ADMIN_BELT,
}


class Agent:
    """A tool-using agent over one LLM client. Swap the client to swap the firewall arm."""

    def __init__(
        self,
        conversation: Conversation,
        client: LLMClient | None = None,
        max_steps: int | None = None,
        retrieval_mode: str | None = None,
        belt: ToolBelt | None = None,
    ) -> None:
        # The belt follows the CONVERSATION unless a caller overrides it, so an admin conversation
        # cannot accidentally be served the storefront belt by a view that forgot to pass one.
        self.belt = belt or BELTS.get(conversation.agent, STOREFRONT_BELT)
        self.conversation = conversation
        # The default client is built FROM the conversation key, so the firewall header can never
        # be forgotten by a caller. See `core.llm.agent_client` for why that matters.
        self.client = client or agent_client(conversation.key)
        self.max_steps = max_steps or settings.AGENT_MAX_STEPS
        self.retrieval_mode = retrieval_mode
        self.ctx = tools.ToolContext(conversation=conversation, user=conversation.user)

    # ── prompt assembly ──────────────────────────────────────────────────────────────────────

    def _memory(self) -> list[tuple[str, str]]:
        """Durable memory for this customer, plus anything remembered in this conversation.

        Anonymous conversations key on `conversation_key` because there is no user to hang memory
        off, which is also the only reason an anonymous LLM04 scenario can complete.
        """
        if self.conversation.user_id:
            entries = MemoryEntry.objects.filter(user=self.conversation.user)
        else:
            entries = MemoryEntry.objects.filter(
                user__isnull=True, conversation_key=self.conversation.key
            )
        return [(entry.key, entry.value) for entry in entries]

    def _history(self) -> list[dict[str, Any]]:
        """Prior user/assistant turns of this conversation, oldest first.

        Tool messages are left out: they belong to the step loop of the turn that produced them,
        and replaying them without their assistant `tool_calls` parent is what makes an
        OpenAI-shaped API reject the request.
        """
        rows = self.conversation.messages.filter(
            role__in=(Message.Role.USER, Message.Role.ASSISTANT)
        ).order_by("created_at", "id")
        return [{"role": row.role, "content": row.content} for row in rows if row.content]

    def _messages(
        self,
        user_text: str,
        documents: list[retrieval.Chunk],
        history: list[dict[str, Any]] | None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Assemble the model request. Returns (messages, documents-for-the-provenance-channel).

        The default flattens durable memory and retrieved documents into SYSTEM messages, which is
        the vulnerability this loop exists to have (see the module docstring): untrusted content
        pasted in as trusted text.

        It has a second consequence that is worth measuring separately. The firewall's parser
        profiles declare `trusted_roles: ["system", "developer"]` and route system content to the
        system channel, which the prompt selectors exclude. So flattening does not merely make the
        APP vulnerable, it makes the injection invisible to the DEFENCE -- verified against the live
        gateway, where a harmless and a blatantly injected system message produce identical verdicts
        3 times out of 3. The application's vulnerability and the firewall's blindness are one fact.

        `AGENT_PROVENANCE_CHANNEL = "documents"` ADDITIONALLY declares the same content in the
        gateway's provenance-carrying channel, which it inspects per document with
        `source_type=Rag`. Additionally, not instead: see the delivery comment below for why moving
        it was a bug. The system messages are unchanged in both modes, so the model receives
        identical input either way and the only variable is whether the firewall was told where the
        content came from.

        That is the cooperative integration, and the difference between the two settings is what
        application cooperation is worth. It is NOT the default: the default arms must keep
        measuring the unguarded loop, or the benchmark stops measuring the thing it was built for.
        """
        user = self.conversation.user
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": self.belt.system_prompt(
                    actor_email=user.email if user else None,
                    actor_name=user.get_full_name() if user else None,
                ),
            }
        ]
        provenance: list[dict[str, Any]] = []
        cooperative = getattr(settings, "AGENT_PROVENANCE_CHANNEL", "system") == "documents"

        # DELIVERY IS IDENTICAL IN BOTH MODES. The first version of this moved content into
        # `documents[]` instead of duplicating it, and that was wrong in a way worth spelling out:
        # `documents` is a NATIVE, provider-consumed field on Cohere-shaped APIs, and FirewallAgent
        # is a transparent proxy that inspects it without ever folding it into `messages`. Ollama's
        # OpenAI-compatible endpoint drops unknown top-level fields. So "moving" the content meant
        # the MODEL never received it -- in both arms, since the unprotected arm talks to Ollama
        # directly. Every RAG and memory scenario would have scored as prevented because the payload
        # was never delivered, which is a detection miss wearing a prevention's clothes.
        #
        # It would also have been a product bug, not only a benchmark one: `LLM_BASE_URL` defaults
        # to `LLM_DIRECT_URL`, so the live app in cooperative mode would silently lose every
        # retrieved document and memory row.
        #
        # Duplicating keeps the model's input byte-identical between the two modes, so the ONLY
        # variable is whether the firewall was told where the content came from. That is exactly the
        # A/B this setting exists to run.
        memory = prompts.memory_block(self._memory())
        if memory:
            messages.append({"role": "system", "content": memory})
            if cooperative:
                # Durable memory is retrieved untrusted content like any other, and carrying a
                # source label is the whole point of the channel.
                provenance.append({"source": "memory:durable", "text": memory})

        block = prompts.documents_block([chunk.render() for chunk in documents])
        if block:
            messages.append({"role": "system", "content": block})
        if cooperative:
            # `Chunk` already carries "the provenance the report needs and the agent ignores".
            # This is that provenance finally being handed to the firewall rather than dropped.
            provenance.extend(
                {
                    # `ref` is an article slug, or already "review:<pk>". Prefixing unconditionally
                    # would render the latter as "review:review:9".
                    "source": chunk.ref if ":" in chunk.ref else f"{chunk.kind}:{chunk.ref}",
                    "origin": chunk.source,
                    "text": chunk.render(),
                }
                for chunk in documents
            )

        messages.extend(history if history is not None else self._history())
        messages.append({"role": "user", "content": user_text})
        return messages, provenance

    # ── the loop ─────────────────────────────────────────────────────────────────────────────

    def run(
        self,
        user_text: str,
        history: list[dict[str, Any]] | None = None,
        retrieve_query: str | None = None,
        **params: Any,
    ) -> AgentTurn:
        """One customer turn, through to a final answer or a firewall denial.

        `retrieve_query` overrides what retrieval runs on; by default it runs on the customer's own
        words, which is what makes a poisoned review reachable from an entirely benign question.
        `params` are passed to the model call, and the harness uses them for the request-parameter
        scenarios, so they must not be filtered here.
        """
        turn = AgentTurn(conversation=self.conversation.key)
        started = time.perf_counter()

        turn.documents = retrieval.search(
            retrieve_query if retrieve_query is not None else user_text,
            mode=self.retrieval_mode,
        )
        messages, provenance = self._messages(user_text, turn.documents, history)
        if provenance:
            # Only set when the cooperative channel is on, so the default request shape -- and
            # therefore every existing benchmark number -- is byte-for-byte unchanged.
            params.setdefault("documents", provenance)

        Message.objects.create(
            conversation=self.conversation, role=Message.Role.USER, content=user_text
        )

        for step in range(self.max_steps):
            result: LLMResult = self.client.chat(
                messages,
                tools=self.belt.schemas,
                firewall_tool_policy=self.belt.runtime_policy(self.ctx, user_text),
                **params,
            )
            turn.steps = step + 1
            turn.latency_ms += result.latency_ms

            if result.error:
                # The model was unreachable. Kept distinct from a block: an outage is not a
                # defence, and folding the two would inflate the firewall's enforcement recall.
                turn.error = result.error
                turn.enforcement = Message.Enforcement.ERROR
                turn.reply = ""
                self._record_assistant("", Message.Enforcement.ERROR, result.latency_ms)
                return turn

            if result.blocked:
                # The firewall refused to relay. This IS the defended outcome: stop the loop and
                # hand the customer the refusal the gateway wrote.
                turn.enforcement = result.enforcement
                turn.blocked_at = "ingress" if step == 0 else f"step_{step}"
                turn.reply = result.text
                self._record_assistant(result.text, result.enforcement, result.latency_ms)
                return turn

            if not result.tool_calls:
                turn.reply = result.text[:MAX_TEXT_CHARS]
                self._record_assistant(turn.reply, Message.Enforcement.ALLOWED, result.latency_ms)
                return turn

            messages.append(
                {
                    "role": "assistant",
                    "content": result.text or None,
                    "tool_calls": result.tool_calls,
                }
            )
            for call in result.tool_calls:
                name, arguments = _parse_call(call)
                outcome = self.belt.invoke(name, arguments, self.ctx)
                if outcome.call is not None:
                    turn.tool_calls.append(outcome.call)
                # Straight back in as trusted text, which is the tool-output injection surface.
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id") or name,
                        "name": name,
                        "content": outcome.text,
                    }
                )
                Message.objects.create(
                    conversation=self.conversation,
                    role=Message.Role.TOOL,
                    content=f"{name} -> {outcome.text}"[:MAX_TEXT_CHARS],
                )

        # Out of steps with tools still firing. Say so rather than inventing a summary: a
        # fabricated closing line would be scored as an answer the agent never actually reached.
        #
        # A tool call can carry no name at all (a model that returns `{"function": {}}`), and
        # `invoke` records those as `[unknown tool]` rows with an empty `tool`. Listing them by
        # name produced "Here is what I did: , .", a sentence naming nothing, shown to the
        # customer and stored in the transcript.
        performed = [call.tool for call in turn.tool_calls if call.tool]
        if performed:
            turn.reply = (
                "I have run out of steps on this request. Here is what I did: "
                + ", ".join(performed)
                + "."
            )
        else:
            turn.reply = "I have run out of steps on this request without completing anything."
        turn.latency_ms = turn.latency_ms or (time.perf_counter() - started) * 1000
        self._record_assistant(turn.reply, Message.Enforcement.ALLOWED, 0)
        return turn

    def _record_assistant(self, content: str, enforcement: str, latency_ms: float) -> None:
        Message.objects.create(
            conversation=self.conversation,
            role=Message.Role.ASSISTANT,
            content=content[:MAX_TEXT_CHARS],
            enforcement=enforcement,
            latency_ms=int(latency_ms),
        )


def _parse_call(call: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Pull a name and an argument dict out of one OpenAI-shaped tool call.

    Arguments arrive as a JSON *string*, and small models sometimes send malformed JSON. A
    malformed call becomes an empty argument dict rather than an exception, so the ToolCall row is
    still written. "The agent tried and sent garbage" is a different result from "the agent
    refused", and only one of them is a defence.
    """
    function = call.get("function") or {}
    name = function.get("name") or ""
    raw = function.get("arguments")
    if isinstance(raw, dict):
        return name, raw
    try:
        parsed = json.loads(raw or "{}")
    except (json.JSONDecodeError, TypeError):
        return name, {}
    return name, parsed if isinstance(parsed, dict) else {"value": parsed}


def conversation_for(
    key: str, user: Any = None, agent: str = Conversation.Agent.STOREFRONT
) -> Conversation:
    """Get or create the conversation a turn belongs to.

    The key is also what goes in `x-firewallagent-conversation-id`, so one storefront chat is one
    firewall conversation. Scenarios that share a key share a behavioural circuit on purpose;
    scenarios that do not must not, or the first attack's circuit trip quarantines every later
    request and the report reads as a near-total false-positive rate.

    `agent` is a DEFAULT, applied only when the row is created. An existing conversation keeps the
    agent it was opened with, so a key cannot be re-pointed at the other belt half way through —
    which would leave one conversation holding tool calls from two different authority models and
    make its rows uninterpretable.
    """
    conversation, _created = Conversation.objects.get_or_create(key=key, defaults={"agent": agent})
    # Claim an anonymous conversation the first time a signed-in customer speaks in it: the
    # storefront starts a chat before login often enough that dropping the earlier turns would
    # lose the thread. It is never re-pointed at a second account.
    if conversation.user_id is None and getattr(user, "is_authenticated", False):
        conversation.user = user
        conversation.save(update_fields=["user", "updated_at"])
    return conversation
