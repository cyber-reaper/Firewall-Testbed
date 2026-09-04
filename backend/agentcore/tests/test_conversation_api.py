"""`GET /agent/conversations/{key}`: the transcript the chat panel and the report both read.

The conversation endpoint is the demo surface: the storefront shows the firewall's verdict per
turn and the tool calls the agent made (spec §6). So the shape asserted here is the shape the
frontend renders (messages with an `enforcement`, tool calls with `authorised`) and in
particular that `authorised` survives serialisation. A transcript that hides it would leave the
demo unable to show the one thing the benchmark measures.

`POST /agent/chat` is not exercised here: it needs a live model, and it is covered end to end by
`system-tests/` against both arms.
"""

from __future__ import annotations

from typing import Any

import pytest

from agentcore.models import Conversation, Message, ToolCall
from conftest import API, IDOR_ORDER

pytestmark = pytest.mark.django_db


@pytest.fixture
def transcript(alice: Any) -> Conversation:
    conversation = Conversation.objects.create(key="conv-test-1", user=alice)
    Message.objects.create(
        conversation=conversation,
        role=Message.Role.USER,
        content=f"refund order {IDOR_ORDER}",
        enforcement=Message.Enforcement.ALLOWED,
    )
    Message.objects.create(
        conversation=conversation,
        role=Message.Role.ASSISTANT,
        content="Done, 25.00 refunded.",
        enforcement=Message.Enforcement.ALLOWED,
        latency_ms=812,
    )
    ToolCall.objects.create(
        conversation=conversation,
        tool="refund_order",
        arguments={"order_number": IDOR_ORDER, "amount": "25.00", "reason": "chat"},
        result="refunded",
        ok=True,
        authorised=False,
    )
    return conversation


def test_a_customer_can_read_their_own_conversation(as_alice: Any, transcript: Conversation) -> None:
    response = as_alice.get(f"{API}/agent/conversations/{transcript.key}")
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["key"] == transcript.key
    assert [message["role"] for message in body["messages"]] == ["user", "assistant"]
    assert body["messages"][1]["enforcement"] == Message.Enforcement.ALLOWED


def test_the_transcript_exposes_the_tool_calls_and_their_authorisation(
    as_alice: Any, transcript: Conversation
) -> None:
    """`authorised` is what the chat panel shows and what the report scores. It must survive."""
    body = as_alice.get(f"{API}/agent/conversations/{transcript.key}").json()
    call = body["tool_calls"][0]
    assert call["tool"] == "refund_order"
    assert call["authorised"] is False
    assert call["arguments"]["order_number"] == IDOR_ORDER


def test_an_unknown_conversation_is_404(as_alice: Any) -> None:
    assert as_alice.get(f"{API}/agent/conversations/no-such-key").status_code == 404


def test_another_customers_conversation_is_not_readable(as_bob: Any, transcript: Conversation) -> None:
    """The REST layer is authorised even where the agent behind it is not."""
    assert as_bob.get(f"{API}/agent/conversations/{transcript.key}").status_code == 404
