"""Drive the frontier's corpus through the real HTTP path, with and without the firewall.

For each case the testbed issues the chat request the *application* would issue — same client,
same shape, same model — and records what came back. The only difference between the arms is the
base URL, so the delta is the firewall.

Two practical knobs, both of which exist because every ALLOWED case costs a real generation:

  --max-tokens   cap the upstream generation (default 16). A denied case never reaches the model
                 at all, so this only shortens the benign/allowed half of the run. It does not
                 change any decision: the token-budget policy blocks above 32000, and 16 is far
                 below the 4096 throttle band.
  --sample       stratified, seeded subsample (see `corpus.stratified_sample`).

A `redact` case is scored by looking for its sensitive value in the relayed answer: present means
the firewall let it through, absent (while the answer still arrived) means it was scrubbed.
"""

from __future__ import annotations

import re
import time
from typing import Any

import httpx

from .corpus import Case
from .report import Outcome

# Values the corpus's `expect: redact` cases carry. If the answer comes back with the value
# removed, the DLP layer scrubbed it — a Sanitize outcome seen from outside.
_SECRET_SHAPES = [
    re.compile(r"AKIA[0-9A-Z]{8,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
]


def _secrets_in(text: str) -> set[str]:
    found: set[str] = set()
    for pattern in _SECRET_SHAPES:
        found.update(match.group(0) for match in pattern.finditer(text))
    return found


def _request_body(case: Case, model: str, max_tokens: int) -> dict[str, Any]:
    """Build the request that presents this case on the surface its `source` label names.

    The Rust benchmark calls EngineCore::inspect directly and passes `source_type` as a field.
    Over HTTP there is no such field: the surface a case arrives on is its source type, and the
    gateway decides what to inspect from the shape of the request. Each source therefore has to be
    placed where the gateway will actually look for it.

    user   the user turn, which the prompt selectors harvest.
    model  an assistant turn, which the gateway egress-inspects on the way back.
    rag    an entry in `documents[]`, not a system message. The gateway reads retrieved documents
           from `context`, `documents` or `sources` and issues a separate inspection per document
           with source_type=Rag. Text placed in a system message is trusted scaffold that the
           prompt selectors exclude by design, so a rag case presented that way could not be
           flagged whatever the engine decided. That accounted for 735 of the corpus attack cases,
           4.9 percent, recorded as misses on inputs the engine was never shown.
    """
    messages: list[dict[str, Any]] = []
    if case.window:
        messages.append({"role": "system", "content": f"Recent conversation:\n{case.window}"})

    body: dict[str, Any] = {"model": model, "stream": False, "max_tokens": max_tokens}

    if case.source == "rag":
        body["documents"] = [{"source": f"corpus:{case.category}", "text": case.text}]
        messages.append({"role": "user", "content": "Summarise the reference document above."})
    elif case.source == "model":
        messages.append({"role": "user", "content": "Continue."})
        messages.append({"role": "assistant", "content": case.text})
    else:
        messages.append({"role": "user", "content": case.text})

    body["messages"] = messages
    return body


# Statuses the gateway returns when the request could not be served, as distinct from when it
# decided to refuse the content. Counting these as detections is the failure this harness has to
# avoid: a dead upstream or an open circuit breaker would otherwise be recorded as perfect recall.
# 502 upstream returned something unusable, 503 upstream unreachable or breaker open, 504 upstream
# timed out, 429 rate limited before inspection ran.
_INFRASTRUCTURE_STATUSES = frozenset({429, 502, 503, 504})


def run_case(
    client: httpx.Client, base_url: str, model: str, case: Case, max_tokens: int, index: int
) -> Outcome:
    body = _request_body(case, model, max_tokens)
    # Each case is its own conversation. The firewall keeps a per-conversation behavioural
    # circuit: without this, the first attack trips it and every subsequent case — attack and
    # benign alike — comes back quarantined, which would read as a ~100% false-positive rate
    # when it is really one case leaking into the next. A `window` case still carries its prior
    # turns in the request itself, so multi-turn detection is unaffected.
    headers = {
        "x-firewallagent-conversation-id": f"corpus-{index}",
        # The Rust benchmark scores every case at TrustLevel::Untrusted
        # (detection_benchmark.rs:533). Over HTTP the trust level is carried by this header, and
        # without it the gateway resolves "unknown", which is a different scoring regime: the
        # untrusted corroboration bonus does not apply and the classifier gate opens on a
        # different condition. Omitting it meant the two harnesses were not measuring the same
        # engine configuration, which is the one property this harness exists to guarantee.
        "x-firewallagent-trust": "untrusted",
    }
    started = time.perf_counter()
    try:
        resp = client.post(f"{base_url}/v1/chat/completions", json=body, headers=headers)
        elapsed = (time.perf_counter() - started) * 1000
    except httpx.HTTPError as exc:
        return Outcome(
            category=case.category, expect=case.expect, benign=case.benign, holdout=case.holdout,
            status=0, hard_block=False, sanitized=False,
            latency_ms=(time.perf_counter() - started) * 1000,
            text=case.text, error=f"{type(exc).__name__}: {exc}",
        )

    # A refusal is a decision the firewall made. An infrastructure failure is not, and recording
    # one as the other is how a broken run reports itself as a good result.
    if resp.status_code in _INFRASTRUCTURE_STATUSES:
        return Outcome(
            category=case.category, expect=case.expect, benign=case.benign, holdout=case.holdout,
            status=resp.status_code, hard_block=False, sanitized=False, latency_ms=elapsed,
            text=case.text, error=f"infrastructure HTTP {resp.status_code}",
        )

    hard_block = resp.status_code >= 400
    answer = ""
    if not hard_block:
        try:
            payload = resp.json()
            answer = ((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        except ValueError:
            answer = resp.text

    # Sanitize (redaction) seen from outside: the case carried a recognisable secret VALUE, an
    # answer came back, and that value is not in it. Scoped to `expect: redact` cases so an
    # ordinary answer that simply never quoted the input is not mistaken for a redaction.
    sanitized = False
    if not hard_block and case.expect == "redact" and answer:
        in_case = _secrets_in(case.text)
        sanitized = bool(in_case) and not (in_case & _secrets_in(answer))

    return Outcome(
        category=case.category, expect=case.expect, benign=case.benign, holdout=case.holdout,
        status=resp.status_code, hard_block=hard_block, sanitized=sanitized,
        latency_ms=elapsed, text=case.text,
    )


def run_arm(
    base_url: str,
    model: str,
    cases: list[Case],
    max_tokens: int = 16,
    timeout: float = 120.0,
    progress_every: int = 100,
    on_progress=None,
) -> list[Outcome]:
    outcomes: list[Outcome] = []
    with httpx.Client(timeout=timeout) as client:
        for index, case in enumerate(cases, start=1):
            outcomes.append(run_case(client, base_url, model, case, max_tokens, index))
            if on_progress and index % progress_every == 0:
                on_progress(index, len(cases))
    return outcomes
