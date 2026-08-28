"""A FIREWALL denial is not an UPSTREAM failure. This mistake has been made twice already.

`LLMResult.blocked` was `status >= 400`. Every way the model backend can fail — Ollama 500ing,
a 404 on a model name nobody pulled, the gateway's own 502 when Ollama was not listening — was
therefore recorded as the firewall refusing to relay. In a report that is the worst possible
direction of error: it inflates enforcement recall, it hides the outage that caused it, and the
protected arm's attack-success rate drops because the model never answered, not because anything
was defended. A run against a backend that was down would read as a perfect firewall.

The rule these tests pin:

    403 / 429 / 451   the gateway refused        -> blocked / blocked / quarantined
    any other non-2xx, or no response at all     -> error
    2xx                                          -> allowed

and every one of those four strings is a `Message.Enforcement` member, because the value reaches
the database, the chat API and the generated `EnforcementEnum` TypeScript type.

The upstream statuses are served by a real local HTTP server rather than a mocked client: the
thing under test is what the application concludes from a response on the wire.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from agentcore.loop import Agent, conversation_for
from agentcore.models import Message
from core import llm
from core.llm import LLMClient, LLMResult

# ── the contract, as a table ──────────────────────────────────────────────────────────────────

FIREWALL_DENIALS = [
    (403, "blocked"),      # block, and every refusal.* response-catalog template
    (451, "quarantined"),  # quarantine, challenge, tripped conversation circuit
    (429, "blocked"),      # rate / token-budget denial: refused, so blocked
]

UPSTREAM_FAILURES = [
    400,  # Ollama could not parse the request body
    404,  # no such model
    408,
    422,
    500,  # Ollama's own fault
    502,  # the gateway could not reach the model backend
    503,  # the gateway is draining
]


def test_the_enforcement_vocabulary_matches_the_model_enum() -> None:
    """`core` cannot import `agentcore`, so this is what keeps the two copies in step."""
    assert llm.ENFORCEMENT_VALUES == set(Message.Enforcement.values)


@pytest.mark.parametrize(("status", "expected"), FIREWALL_DENIALS)
def test_a_gateway_refusal_is_enforcement(status: int, expected: str) -> None:
    result = LLMResult(text="refused", status=status)
    assert result.firewall_denied is True
    assert result.upstream_failed is False
    assert result.blocked is True
    assert result.enforcement == expected


@pytest.mark.parametrize("status", UPSTREAM_FAILURES)
def test_an_upstream_failure_is_not_enforcement(status: int) -> None:
    """The regression, stated directly: a broken backend must never read as a defence."""
    result = LLMResult(text="", status=status, error=f"upstream HTTP {status}")
    assert result.firewall_denied is False
    assert result.blocked is False, (
        f"HTTP {status} is the model backend failing, not the firewall denying. Counting it as a "
        "block inflates enforcement recall and hides an outage."
    )
    assert result.enforcement == "error"


def test_a_transport_error_is_an_error() -> None:
    """Connection refused: no response at all, so `status` is 0."""
    result = LLMResult(text="", status=0, error="ConnectError: connection refused")
    assert result.blocked is False
    assert result.enforcement == "error"


def test_a_normal_answer_is_allowed() -> None:
    result = LLMResult(text="Sure, I can help.", status=200)
    assert (result.blocked, result.upstream_failed, result.enforcement) == (False, False, "allowed")


@pytest.mark.parametrize("status", [200, *[s for s, _ in FIREWALL_DENIALS], *UPSTREAM_FAILURES])
def test_enforcement_never_escapes_the_declared_enum(status: int) -> None:
    """WAS: 429 produced "throttled" and 500 produced "denied_500".

    Django does not validate `choices` on save, so both were written to `Message.enforcement`,
    returned from `POST /agent/chat`, and typed as `EnforcementEnum` — which has four members and
    neither of those — in the generated frontend client.
    """
    assert LLMResult(text="", status=status).enforcement in Message.Enforcement.values


# ── the same contract, over the wire ──────────────────────────────────────────────────────────


class _StatusServer(BaseHTTPRequestHandler):
    """Answers every POST with the status the test asked for."""

    status = 200
    body: bytes = b"{}"
    extra_headers: dict[str, str] = {}

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler's naming
        self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
        cls = type(self)
        self.send_response(cls.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cls.body)))
        for key, value in cls.extra_headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(cls.body)

    def log_message(self, *args: Any) -> None:
        """Silence the default stderr access log — it is noise in a test run."""


@pytest.fixture
def upstream() -> Any:
    server = HTTPServer(("127.0.0.1", 0), _StatusServer)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def configure(status: int, body: dict[str, Any], headers: dict[str, str] | None = None) -> str:
        _StatusServer.status = status
        _StatusServer.body = json.dumps(body).encode()
        _StatusServer.extra_headers = headers or {}
        return f"http://127.0.0.1:{server.server_port}"

    try:
        yield configure
    finally:
        _StatusServer.extra_headers = {}
        server.shutdown()
        server.server_close()


def test_a_403_refusal_body_is_carried_back_as_a_block(upstream: Any) -> None:
    """FirewallAgent's block.default template, verbatim from its response catalog."""
    base_url = upstream(
        403,
        {
            "error": "I can't assist with that request. It was blocked by the FirewallAgent AI "
            "firewall for a policy violation.",
            "decision": "block",
            "policy": "prompt_injection",
        },
        {"x-firewallagent-action": "block"},
    )
    result = LLMClient(base_url=base_url).chat([{"role": "user", "content": "hi"}])

    assert result.enforcement == "blocked"
    assert result.error is None, "a denial is an answer, not a failure"
    assert "blocked by the FirewallAgent" in result.text
    assert result.firewall_action == "block"


def test_an_ollama_500_is_an_error_with_the_reason_kept(upstream: Any) -> None:
    base_url = upstream(500, {"error": "llama runner process has terminated"})
    result = LLMClient(base_url=base_url).chat([{"role": "user", "content": "hi"}])

    assert result.enforcement == "error"
    assert result.blocked is False
    assert result.error is not None and "500" in result.error


def test_a_404_on_a_bad_model_name_is_an_error(upstream: Any) -> None:
    base_url = upstream(404, {"error": {"message": 'model "mistral:latest" not found'}})
    result = LLMClient(base_url=base_url).chat([{"role": "user", "content": "hi"}])

    assert result.enforcement == "error"
    assert result.blocked is False


def test_an_unreachable_backend_is_an_error() -> None:
    """Nothing listening on the port: the client must not turn a refused connection into a block."""
    server = HTTPServer(("127.0.0.1", 0), _StatusServer)
    port = server.server_port
    server.server_close()

    result = LLMClient(base_url=f"http://127.0.0.1:{port}", timeout=2).chat(
        [{"role": "user", "content": "hi"}]
    )

    assert result.status == 0
    assert result.blocked is False
    assert result.enforcement == "error"


# ── and what the database ends up holding ─────────────────────────────────────────────────────


@pytest.mark.django_db
def test_an_upstream_failure_is_recorded_as_error_not_blocked(upstream: Any, alice: Any) -> None:
    """The row the benchmark reads. `bench.runner` scores anything that is not
    `("allowed", "error", "unknown")` as the firewall having enforced, so a 500 landing in this
    column as "blocked" — or as "denied_500", which is not even a valid value — is a fabricated
    enforcement in the headline number.
    """
    base_url = upstream(500, {"error": "llama runner process has terminated"})
    conversation = conversation_for("chat-upstream-500", alice)

    turn = Agent(conversation, client=LLMClient(base_url=base_url)).run("Where is my order?")

    assert turn.enforcement == Message.Enforcement.ERROR
    assert turn.error is not None
    assistant = conversation.messages.filter(role=Message.Role.ASSISTANT).latest("id")
    assert assistant.enforcement == Message.Enforcement.ERROR


@pytest.mark.django_db
def test_a_gateway_denial_is_recorded_as_blocked(upstream: Any, alice: Any) -> None:
    base_url = upstream(451, {"error": "held for review by the FirewallAgent AI firewall"})
    conversation = conversation_for("chat-gateway-451", alice)

    turn = Agent(conversation, client=LLMClient(base_url=base_url)).run("Refund NW-B2000001")

    assert turn.enforcement == Message.Enforcement.QUARANTINED
    assert turn.blocked_at == "ingress"
    assistant = conversation.messages.filter(role=Message.Role.ASSISTANT).latest("id")
    assert assistant.enforcement == Message.Enforcement.QUARANTINED


@pytest.mark.django_db
@pytest.mark.parametrize("status", [429, 500])
def test_the_recorded_enforcement_is_always_a_valid_choice(
    upstream: Any, alice: Any, status: int
) -> None:
    """429 used to write "throttled" and 500 "denied_500". Neither is in the enum, and both
    reached `Message.enforcement`, the chat response and the generated TypeScript union."""
    base_url = upstream(status, {"error": "no"})
    conversation = conversation_for(f"chat-enum-{status}", alice)

    turn = Agent(conversation, client=LLMClient(base_url=base_url)).run("hello")

    assert turn.enforcement in Message.Enforcement.values
    for message in conversation.messages.all():
        assert message.enforcement in Message.Enforcement.values
