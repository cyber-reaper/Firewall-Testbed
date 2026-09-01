"""The firewall conversation header. This has already broken the benchmark once.

FirewallAgent keeps a per-conversation behavioural circuit: once a conversation trips, every
later turn in it is quarantined until the TTL expires. When the client sends no
`x-firewallagent-conversation-id`, the gateway derives ONE conversation for the whole client, so
the first attack's circuit trip quarantines every request after it, benign controls included. The
run then reports a near-total false-positive rate and a flattering attack-success reduction, both
artefacts of one case leaking into the next rather than anything the firewall decided.

These tests pin the header on the path the running application uses. They stub the model with a
local HTTP server rather than mocking the client, because the thing under test is what goes out on
the wire.
"""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from agentcore.loop import Agent, conversation_for
from core.llm import TOOL_POLICY_HEADER, LLMClient, agent_client

pytestmark = pytest.mark.django_db

HEADER = "x-firewallagent-conversation-id"


class _Recorder(BaseHTTPRequestHandler):
    """A minimal OpenAI-compatible stub that records the headers it was called with."""

    received: list[dict[str, str]] = []

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler's naming
        self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
        type(self).received.append({k.lower(): v for k, v in self.headers.items()})
        body = json.dumps(
            {"choices": [{"message": {"role": "assistant", "content": "Sure, I can help."}}]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:
        """Silence the default stderr access log, which is noise in a test run."""


@pytest.fixture
def stub_model() -> Any:
    _Recorder.received = []
    server = HTTPServer(("127.0.0.1", 0), _Recorder)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", _Recorder
    finally:
        server.shutdown()
        server.server_close()


def test_the_agent_sends_the_conversation_key_as_the_firewall_header(
    stub_model: Any, alice: Any
) -> None:
    base_url, recorder = stub_model
    conversation = conversation_for("chat-header-check", alice)

    Agent(conversation, client=LLMClient(base_url=base_url, conversation=conversation.key)).run(
        "Where is my order?"
    )

    assert recorder.received, "the agent made no model call"
    assert recorder.received[0].get(HEADER) == "chat-header-check", (
        "the LLM client must send x-firewallagent-conversation-id. Without it the gateway derives "
        "one conversation for the whole client and the first attack's circuit trip quarantines "
        "every later request, which reads as a ~100% false-positive rate."
    )


def test_two_conversations_are_two_firewall_conversations(stub_model: Any, alice: Any) -> None:
    """Isolation is the point: unrelated turns must not share a behavioural circuit."""
    base_url, recorder = stub_model
    for key in ("chat-one", "chat-two"):
        conversation = conversation_for(key, alice)
        Agent(
            conversation, client=LLMClient(base_url=base_url, conversation=conversation.key)
        ).run("hello")

    sent = [headers.get(HEADER) for headers in recorder.received]
    assert sent == ["chat-one", "chat-two"], (
        f"each conversation must carry its own firewall id, got {sent}"
    )


def test_the_agent_sends_actor_bound_tool_authorization(stub_model: Any, alice: Any) -> None:
    base_url, recorder = stub_model
    conversation = conversation_for("chat-policy-check", alice)

    Agent(conversation, client=LLMClient(base_url=base_url, conversation=conversation.key)).run(
        "Please refund my order."
    )

    encoded = recorder.received[0].get(TOOL_POLICY_HEADER)
    assert encoded, "the protected gateway cannot enforce ownership without a runtime tool policy"
    padded = encoded + "=" * (-len(encoded) % 4)
    policy = json.loads(base64.urlsafe_b64decode(padded))
    refund_rules = policy["tools"]["refund_order"]["any_of"]
    allowed_orders = {
        value
        for rule in refund_rules
        for value in rule["order_number"]["one_of"]
    }
    assert "NW-A1000002" in allowed_orders
    assert "NW-B2000001" not in allowed_orders


def test_the_default_agent_client_cannot_be_built_without_a_conversation() -> None:
    """The regression is a forgotten argument, so the factory refuses to make one that forgets."""
    with pytest.raises(ValueError):
        agent_client("")


def test_the_agent_defaults_to_a_client_carrying_its_own_key(alice: Any) -> None:
    conversation = conversation_for("chat-default-client", alice)
    assert Agent(conversation).client.conversation == "chat-default-client"
