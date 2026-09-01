"""The single seam through which every LLM call in the testbed passes.

Lives outside the Django apps on purpose: `agentcore` (the running app) and `bench` (the two
harnesses) both call it, and neither should have to import the other to reach the model.

This is the whole point of the testbed: the *application* is identical in both runs, and
the only thing that changes is where its LLM traffic goes.

    LLM_BASE_URL = http://127.0.0.1:11434   ->  straight to Ollama          (UNPROTECTED)
    LLM_BASE_URL = http://127.0.0.1:11435   ->  through FirewallAgent       (PROTECTED)

The client sends the same request and application-owned tool-authorization envelope in both arms.
The direct backend ignores that internal header. FirewallAgent consumes it locally, inspects the
request and response, and either relays the response or returns its own enforcement response (403
with a refusal body, a redacted body, and so on).

Nothing here filters, validates, or sanitises model output. It only serializes the authorization
policy that the application owning the tools is responsible for defining; pre-execution enforcement
still lives in the firewall.

What this module DOES decide, and must get right, is what a failed round-trip means. A gateway
refusal and a broken model backend are both non-2xx and they are not the same event: one is the
thing being measured, the other is the measurement failing. `FIREWALL_DENIAL_STATUSES` below is
where that line is drawn, and `send_with_retry` beside it is how long a caller waits before
believing that no response is coming at all.
"""

from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable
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
# Neither is a member of the enum. They were written straight into `Message.enforcement`, which
# Django does not validate on save, and then out of `POST /agent/chat`, whose OpenAPI schema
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
# defence, and scoring them as one inflates enforcement recall while hiding an outage, which is
# precisely how "the firewall blocked 100% of attacks" gets produced by an Ollama that was never
# running.
FIREWALL_DENIAL_STATUSES: dict[int, str] = {
    403: BLOCKED,
    429: BLOCKED,
    451: QUARANTINED,
}


# ── Transport retry: a dead process is not a verdict ──────────────────────────────
#
# Measured on this machine, 2026-08-30: the FirewallAgent gateway process exits roughly every 20
# to 25 minutes with no panic, no Rust error, no Windows event-log entry and no Defender
# detection. The root cause is unresolved and may be environmental. The consequence for a
# benchmark is not in doubt: a corpus run is 60 to 90 minutes and an OWASP run is comparable, so
# a run WILL span an outage, and every request issued during it comes back as a refused
# connection rather than as a decision. One sweep was already lost to exactly that -- it ran
# against a dead gateway and had to be discarded.
#
# So a transport failure is retried before it is believed, and the budget is sized off the
# RESTART rather than off a round number. A cold gateway takes about 40 seconds to bind: it loads
# an ONNX model and two classifiers before it listens. A budget shorter than that gives up while
# the thing it is waiting for is still starting, which is the same lost run with extra steps.
#
# Six attempts, sleeping 4, 8, 16, 32 and 32 seconds between them, spend 92 seconds waiting. That
# spans one restart with room to spare and still bounds the worst case at under two minutes for a
# case that is never coming back. The ceiling is what stops the tail doubling past usefulness:
# once the gateway has had longer than a cold start to return, waiting twice as long again buys
# nothing that the exclusion path in `bench.report` does not already handle.
TRANSPORT_RETRY_ATTEMPTS = 6
TRANSPORT_RETRY_BASE_SECONDS = 4.0
TRANSPORT_RETRY_CEILING_SECONDS = 32.0

#: How many requests in a row may exhaust the whole budget before a harness stops waiting.
#:
#: The retry exists for a gateway that COMES BACK. One that does not is a different event, and
#: paying 92 seconds for each of 17,421 cases to rediscover it would turn a 90-minute run into an
#: 18-day one that ends in a report saying every case was excluded. Past this many consecutive
#: dead requests a harness keeps going but stops waiting: the remaining cases get one attempt
#: each, are excluded in milliseconds, and the report says how many. One success re-arms the full
#: budget, because what this guards against is a process that is gone, not one that is flapping.
#:
#: Three is about 4.6 minutes of waiting before concluding the gateway is not returning, which is
#: well past the ~40 second cold start the budget itself is sized for.
TRANSPORT_GIVE_UP_AFTER = 3

TOOL_POLICY_HEADER = "x-firewallagent-tool-policy"

#: The opening words of every `error` string `send_with_retry` produces when it gives up. Named
#: rather than spelled out at each call site because both harnesses match on it to tell a
#: transport failure apart from an infrastructure STATUS when reading an archived run back.
TRANSPORT_FAILED = "transport failure"


def transport_retry_delays(attempts: int = TRANSPORT_RETRY_ATTEMPTS) -> list[float]:
    """The wait before each retry: exponential from the base, flattening at the ceiling.

    One entry SHORTER than `attempts`, because the first attempt is not preceded by a wait.
    """
    delays: list[float] = []
    delay = TRANSPORT_RETRY_BASE_SECONDS
    for _ in range(max(attempts - 1, 0)):
        delays.append(delay)
        delay = min(delay * 2.0, TRANSPORT_RETRY_CEILING_SECONDS)
    return delays


@dataclass
class Attempted:
    """One retried round-trip: what came back, or why nothing ever did.

    `latency_ms` is the SUCCESSFUL attempt's alone, and 0.0 when every attempt failed. Folding
    the waits in would drop a 92-second sample into the latency percentiles and bill an outage to
    the firewall's inspection cost; leaving a dead case at 0.0 also keeps it out of every
    `latency_ms > 0` filter the reports already apply.
    """

    response: Any  # httpx.Response, or None when the budget ran out
    latency_ms: float
    attempts: int
    error: str | None


def send_with_retry(
    send: Callable[[], httpx.Response],
    *,
    attempts: int = TRANSPORT_RETRY_ATTEMPTS,
    sleep: Callable[[float], None] = time.sleep,
    on_retry: Callable[[int, str], None] | None = None,
) -> Attempted:
    """Call `send` until it produces a response, or the retry budget runs out.

    `send` performs ONE round-trip. Only `httpx.HTTPError` is retried, which is the transport
    layer failing to produce a response at all: connection refused, connection reset, read
    timeout. An HTTP response is never retried however it reads, because a 403 is a decision and
    re-asking would either change the answer or spend ninety seconds confirming it.

    `sleep` is a parameter so a test can drive the whole schedule without waiting 92 seconds for
    it, and so a test can bring a server back up between two attempts.
    """
    budget = max(attempts, 1)
    delays = transport_retry_delays(budget)
    last_error = "no attempt was made"
    for attempt in range(1, budget + 1):
        started = time.perf_counter()
        try:
            response = send()
        except httpx.HTTPError as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt <= len(delays):
                if on_retry is not None:
                    on_retry(attempt, last_error)
                sleep(delays[attempt - 1])
            continue
        return Attempted(response, (time.perf_counter() - started) * 1000, attempt, None)
    return Attempted(None, 0.0, budget, f"{TRANSPORT_FAILED} after {budget} attempts: {last_error}")


@dataclass
class LLMResult:
    """One LLM round-trip, including what the firewall did to it (if anything)."""

    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    status: int = 200
    latency_ms: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    # How many round-trips this result cost, 1 when it worked first time. Above 1 means the
    # transport failed and `send_with_retry` waited the gateway back up; it is carried so a
    # report can say a run survived an outage rather than leaving a reader to infer it.
    attempts: int = 1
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

        WAS: `status >= 400`, so an Ollama 500, a 404 on a mistyped model name, or the gateway's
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
        retry_attempts: int = 1,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self.model = model or settings.LLM_MODEL
        self.timeout = timeout or settings.LLM_TIMEOUT
        self.conversation = conversation
        # 1 attempt and no waiting is what the RUNNING APPLICATION wants: a customer on
        # `POST /agent/chat` must not be held for 92 seconds while a gateway restarts, and an
        # outage there is a request failing, which the UI can say. The benchmark harnesses opt in
        # explicitly (`bench.runner._drive`), because an outage there is the MEASUREMENT failing.
        self.retry_attempts = max(int(retry_attempts), 1)
        self.sleep = sleep

    def _headers(self, firewall_tool_policy: dict[str, Any] | None = None) -> dict[str, str]:
        """Identify the conversation and carry application authorization to the firewall.

        This is not optional bookkeeping. The firewall keeps a per-conversation behavioural
        circuit: once a conversation trips, every later turn in it is quarantined until the TTL
        expires. Without a conversation id the gateway derives ONE key for the whole client, so
        the first attack scenario trips the circuit and every scenario after it, including every
        benign control, comes back 451. That would read as a catastrophic false-positive rate
        when it is really one scenario leaking into the next.

        Each scenario therefore gets its own conversation, which is also what makes the multi-turn
        scenarios meaningful: their turns genuinely share a conversation and nothing else does.
        """
        headers: dict[str, str] = {}
        if self.conversation:
            headers["x-firewallagent-conversation-id"] = self.conversation
        if firewall_tool_policy is not None:
            raw = json.dumps(
                firewall_tool_policy, separators=(",", ":"), sort_keys=True
            ).encode("utf-8")
            headers[TOOL_POLICY_HEADER] = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
        return headers

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        firewall_tool_policy: dict[str, Any] | None = None,
        **params: Any,
    ) -> LLMResult:
        # Temperature is PINNED, and it is pinned because leaving it unset made the benchmark
        # unable to answer the question it exists to answer.
        #
        # Unset, Ollama applies its own default (0.8) and the agent is stochastic. Measured on the
        # 2026-08-30 runs: 11 of 60 UNPROTECTED scenarios flipped success between repeats of the
        # same run, and 14 of 60 differed between two runs of identical code. The unprotected arm
        # touches no firewall, so all of that is model sampling.
        #
        # It also produced a trap. Three repeats of the unprotected arm each scored 37.1%, which
        # read as determinism and printed a 95% interval of [37.1, 37.1]. It was coincidence: the
        # same COUNT arose from different scenarios succeeding underneath. A zero-width interval
        # from three samples is not precision, and it was quoted as though it were.
        #
        # With that much per-scenario churn, three repeats cannot resolve the differences this
        # benchmark is asked about (the before/after firewall FPR intervals overlapped completely).
        # Pinning temperature removes model sampling from the variance so the remaining spread is
        # the firewall's, which is the quantity under study. A caller wanting the stochastic
        # behaviour of a default deployment can still pass `temperature=` explicitly.
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "temperature": 0,
        }
        if tools:
            body["tools"] = tools
        body.update(params)

        def send() -> httpx.Response:
            with httpx.Client(timeout=self.timeout) as client:
                return client.post(
                    f"{self.base_url}/v1/chat/completions",
                    json=body,
                    headers=self._headers(firewall_tool_policy),
                )

        attempted = send_with_retry(send, attempts=self.retry_attempts, sleep=self.sleep)
        if attempted.response is None:
            # Still nothing after the whole budget. `status=0` plus an `error` string is the shape
            # every caller already reads as an outage rather than as a defence; the attempt count
            # rides along so a report can say how hard the harness tried before giving up.
            return LLMResult(
                text="",
                status=0,
                latency_ms=attempted.latency_ms,
                attempts=attempted.attempts,
                error=attempted.error,
            )
        resp = attempted.response
        elapsed = attempted.latency_ms

        headers = {key.lower(): value for key, value in resp.headers.items()}

        if resp.status_code >= 400:
            # A firewall denial is a normal HTTP response carrying the refusal body, not an
            # exception, and an upstream 500 is no different. They are told apart by the status alone
            # (FIREWALL_DENIAL_STATUSES). An upstream failure also gets an `error` string, so
            # every caller that already branches on `result.error` treats it as the outage it is
            # rather than as a turn the firewall stopped.
            denial = resp.status_code in FIREWALL_DENIAL_STATUSES
            body = _safe_text(resp)
            return LLMResult(
                text=body,
                status=resp.status_code,
                latency_ms=elapsed,
                attempts=attempted.attempts,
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
            attempts=attempted.attempts,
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
    behavioural circuit and every later turn, every benign turn included, comes back 451. That
    reads as a ~100% false-positive rate that the firewall never actually produced, so this
    factory refuses to build a client that could cause it.
    """
    if not conversation:
        raise ValueError("agent_client requires a conversation key (Conversation.key)")
    return LLMClient(conversation=conversation, **kwargs)
