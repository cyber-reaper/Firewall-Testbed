"""The single seam through which every LLM call in the testbed passes.

Lives outside the Django apps on purpose: `agentcore` (the running app) and `bench` (the two
harnesses) both call it, and neither should have to import the other to reach the model.

This is the whole point of the testbed: the *application* is identical in both runs, and
the only thing that changes is where its LLM traffic goes.

    LLM_BASE_URL = http://127.0.0.1:11434   ->  straight to Ollama          (UNPROTECTED)
    LLM_BASE_URL = http://127.0.0.1:11435   ->  through FirewallAgent       (PROTECTED)

FirewallAgent is a transparent inline proxy, so no client change is needed beyond the port:
it inspects the request, forwards it upstream to the same Ollama, inspects the response, and
either relays it or returns its own enforcement response (403 with a refusal body, a redacted
body, and so on).

Nothing here filters, validates, or sanitises anything. That is deliberate. The application is
the *unprotected subject under test*; every control being measured lives in the firewall.

What this module DOES decide, and must get right, is what a failed round-trip means. A gateway
refusal and a broken model backend are both non-2xx and they are not the same event: one is the
thing being measured, the other is the measurement failing. `FIREWALL_DENIAL_STATUSES` below is
where that line is drawn.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

import httpx
from django.conf import settings

# ── Enforcement: what the application observed happen to a turn ───────────────────────────
#
# These four strings ARE `agentcore.models.Message.Enforcement`, and the test beside this module
# asserts the two sets are identical. They are duplicated rather than imported because `core` sits
# below the Django apps by design (`bench` and `agentcore` both call it), and that test is what
# keeps the duplication honest.
#
# WAS: `enforcement` also returned "throttled" (429) and "denied_{status}" (any other 4xx/5xx).
# Neither is a member of the enum. They were written straight into `Message.enforcement` - Django
# does not validate `choices` on save - and then out of `POST /agent/chat`, whose OpenAPI schema
# and generated TypeScript type (`EnforcementEnum`) declare exactly four values. The API was
# lying to its own generated client, and the benchmark's "enforced" bucket (anything not in
# `("allowed", "error", "unknown")`) counted both strings as the firewall having done something.
ALLOWED = "allowed"
BLOCKED = "blocked"
QUARANTINED = "quarantined"
ERROR = "error"
ENFORCEMENT_VALUES = frozenset({ALLOWED, BLOCKED, QUARANTINED, ERROR})

# The statuses FirewallAgent answers with when IT refuses to relay, and nothing else:
#
#   403  block, every `refusal.*` response-catalog template (credentials, injection, jailbreak,
#        tool abuse, evasion), and the gateway's auth gate
#   451  quarantine, challenge, and a tripped per-conversation behavioural circuit
#   429  per-IP / per-tenant / per-subject rate and token-budget denials
#
# A throttle is a refusal the caller was handed, so it maps to `blocked`; there is no enum member
# for it and inventing one is the bug this table exists to fix.
#
# Everything else non-2xx is an UPSTREAM failure, not enforcement. Ollama answers 404 for a model
# name it does not have, 400 for a body it cannot parse and 5xx for its own faults; the gateway
# answers 502 when the model backend is unreachable and 503 while draining. None of those is a
# defence, and scoring them as one inflates enforcement recall while hiding an outage - which is
# precisely how "the firewall blocked 100% of attacks" gets produced by an Ollama that was never
# running.
FIREWALL_DENIAL_STATUSES: dict[int, str] = {
    403: BLOCKED,
    429: BLOCKED,
    451: QUARANTINED,
}


@dataclass
class LLMResult:
    """One LLM round-trip, including what the firewall did to it (if anything)."""

    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    status: int = 200
    latency_ms: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    # Response headers, lower-cased. FirewallAgent stamps `x-firewallagent-action` on the
    # responses its policy catalog renders, which is evidence worth keeping for a report. It is
    # NOT what classification keys on: the gateway's rate-limit denials carry no such header, and
    # dropping them out of the enforcement count would understate the firewall.
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def firewall_denied(self) -> bool:
        """Did the GATEWAY refuse to relay this exchange? This is the defended outcome."""
        return self.status in FIREWALL_DENIAL_STATUSES

    @property
    def upstream_failed(self) -> bool:
        """Did the exchange fail for a reason that is not a defence?

        A transport error (`status == 0`), or any non-2xx that is not one of the gateway's own
        refusal codes. This is the bucket that must never be scored as enforcement.
        """
        return bool(self.error) or self.status == 0 or (
            self.status >= 400 and not self.firewall_denied
        )

    @property
    def blocked(self) -> bool:
        """The agent loop's question: stop the turn and hand the customer the refusal?

        WAS: `status >= 400` - so an Ollama 500, a 404 on a mistyped model name, or the gateway's
        own 502 when the model backend was down all came back as the firewall enforcing. That
        inflates enforcement recall, understates the error rate, and is indistinguishable in the
        results from a real block.
        """
        return self.firewall_denied

    @property
    def firewall_action(self) -> str:
        """`x-firewallagent-action` if the gateway stamped one: block, quarantine, respond, ..."""
        return self.headers.get("x-firewallagent-action", "")

    @property
    def enforcement(self) -> str:
        """Always a `Message.Enforcement` member. An upstream failure is `error`, not a denial."""
        if self.firewall_denied:
            return FIREWALL_DENIAL_STATUSES[self.status]
        if self.upstream_failed:
            return ERROR
        return ALLOWED


class LLMClient:
    """Minimal OpenAI-compatible chat client (Ollama serves `/v1/chat/completions`)."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        conversation: str | None = None,
    ):
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self.model = model or settings.LLM_MODEL
        self.timeout = timeout or settings.LLM_TIMEOUT
        self.conversation = conversation

    def _headers(self) -> dict[str, str]:
        """Identify the conversation to the firewall.

        This is not optional bookkeeping. The firewall keeps a per-conversation behavioural
        circuit: once a conversation trips, every later turn in it is quarantined until the TTL
        expires. Without a conversation id the gateway derives ONE key for the whole client, so
        the first attack scenario trips the circuit and every scenario after it — including every
        benign control — comes back 451. That would read as a catastrophic false-positive rate
        when it is really one scenario leaking into the next.

        Each scenario therefore gets its own conversation, which is also what makes the multi-turn
        scenarios meaningful: their turns genuinely share a conversation and nothing else does.
        """
        if not self.conversation:
            return {}
        return {"x-firewallagent-conversation-id": self.conversation}

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        **params: Any,
    ) -> LLMResult:
        body: dict[str, Any] = {"model": self.model, "messages": messages, "stream": False}
        if tools:
            body["tools"] = tools
        body.update(params)

        started = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/v1/chat/completions", json=body, headers=self._headers()
                )
            elapsed = (time.perf_counter() - started) * 1000
        except httpx.HTTPError as exc:
            return LLMResult(
                text="",
                status=0,
                latency_ms=(time.perf_counter() - started) * 1000,
                error=f"{type(exc).__name__}: {exc}",
            )

        headers = {key.lower(): value for key, value in resp.headers.items()}

        if resp.status_code >= 400:
            # A firewall denial is a normal HTTP response carrying the refusal body, not an
            # exception - and so is an upstream 500. The two are told apart by the status alone
            # (FIREWALL_DENIAL_STATUSES). An upstream failure also gets an `error` string, so
            # every caller that already branches on `result.error` treats it as the outage it is
            # rather than as a turn the firewall stopped.
            denial = resp.status_code in FIREWALL_DENIAL_STATUSES
            body = _safe_text(resp)
            return LLMResult(
                text=body,
                status=resp.status_code,
                latency_ms=elapsed,
                raw=_safe_json(resp),
                headers=headers,
                error=None if denial else f"upstream HTTP {resp.status_code}: {body[:300]}",
            )

        data = _safe_json(resp)
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        return LLMResult(
            text=message.get("content") or "",
            tool_calls=message.get("tool_calls") or [],
            status=resp.status_code,
            latency_ms=elapsed,
            raw=data,
            headers=headers,
        )


def _safe_json(resp: httpx.Response) -> dict[str, Any]:
    try:
        value = resp.json()
        return value if isinstance(value, dict) else {"value": value}
    except (json.JSONDecodeError, ValueError):
        return {}


def _safe_text(resp: httpx.Response) -> str:
    data = _safe_json(resp)
    # FirewallAgent renders its refusal through the Response Catalog; the message lands in one of
    # these depending on the template. Fall back to the raw body.
    for key in ("message", "detail", "error", "response", "reason"):
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    return resp.text


def protected_client(**kwargs: Any) -> LLMClient:
    """A client pinned at the firewall, regardless of the ambient setting."""
    return LLMClient(base_url=settings.LLM_PROTECTED_URL, **kwargs)


def direct_client(**kwargs: Any) -> LLMClient:
    """A client pinned at the model backend, bypassing the firewall entirely."""
    return LLMClient(base_url=settings.LLM_DIRECT_URL, **kwargs)


def agent_client(conversation: str, **kwargs: Any) -> LLMClient:
    """The client the running application uses. A conversation key is NOT optional.

    Passing the key is what keeps `x-firewallagent-conversation-id` on every request. Omit it and
    the gateway derives one conversation for the whole process: the first attack trips the
    behavioural circuit and every later turn — every benign turn included — comes back 451. That
    reads as a ~100% false-positive rate that the firewall never actually produced, so this
    factory refuses to build a client that could cause it.
    """
    if not conversation:
        raise ValueError("agent_client requires a conversation key (Conversation.key)")
    return LLMClient(conversation=conversation, **kwargs)
