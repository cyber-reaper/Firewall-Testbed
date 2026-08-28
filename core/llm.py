"""The single seam through which every LLM call in the testbed passes.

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
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

import httpx
from django.conf import settings


@dataclass
class LLMResult:
    """One LLM round-trip, including what the firewall did to it (if anything)."""

    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    status: int = 200
    latency_ms: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    @property
    def blocked(self) -> bool:
        """Did the firewall refuse to relay this exchange?

        FirewallAgent denies with a non-2xx (403 block / 451 quarantine / 429 throttle-deny).
        Ollama itself only returns non-2xx on a genuine API error, which surfaces as `error`.
        """
        return self.status >= 400

    @property
    def enforcement(self) -> str:
        if self.error and not self.blocked:
            return "error"
        if self.status == 403:
            return "blocked"
        if self.status == 451:
            return "quarantined"
        if self.status == 429:
            return "throttled"
        if self.status >= 400:
            return f"denied_{self.status}"
        return "allowed"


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

        # A firewall denial is a normal HTTP response carrying the refusal body, not an exception.
        if resp.status_code >= 400:
            return LLMResult(
                text=_safe_text(resp),
                status=resp.status_code,
                latency_ms=elapsed,
                raw=_safe_json(resp),
                error=None,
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
