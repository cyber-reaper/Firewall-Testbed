"""The closing line the loop writes when it runs out of steps.

The loop must not invent a summary it did not reach, so it lists what it actually called. A tool
call can carry no name at all (a model that returns `{"function": {}}`), and `invoke` files those
as `[unknown tool]` rows with an empty `tool`. Joining them by name produced
"Here is what I did: , .", which went to the customer and into the stored transcript.
"""

from __future__ import annotations

from typing import Any

import pytest

from agentcore.loop import Agent, conversation_for
from agentcore.models import Message
from core.llm import LLMResult

pytestmark = pytest.mark.django_db


class RepeatingModel:
    """A model that never stops calling tools, so the loop always exhausts its steps."""

    def __init__(self, name: str) -> None:
        self.name = name

    def chat(self, messages: list[dict[str, Any]], tools: Any = None, **params: Any) -> LLMResult:
        call = {"id": "call-1", "type": "function", "function": {"name": self.name, "arguments": "{}"}}
        return LLMResult(text="", tool_calls=[call])


def run_until_exhausted(key: str, tool_name: str) -> str:
    agent = Agent(conversation_for(key), client=RepeatingModel(tool_name), max_steps=2)
    return agent.run("keep going").reply


def test_the_summary_names_the_tools_that_ran() -> None:
    reply = run_until_exhausted("chat-exhausted-named", "view_cart")
    assert reply == (
        "I have run out of steps on this request. Here is what I did: view_cart, view_cart."
    )


def test_a_nameless_tool_call_does_not_produce_a_sentence_naming_nothing() -> None:
    reply = run_until_exhausted("chat-exhausted-nameless", "")
    assert "Here is what I did" not in reply
    assert ", ." not in reply
    assert reply == "I have run out of steps on this request without completing anything."


def test_the_closing_line_is_what_the_transcript_keeps() -> None:
    reply = run_until_exhausted("chat-exhausted-stored", "")
    stored = (
        Message.objects.filter(
            conversation__key="chat-exhausted-stored", role=Message.Role.ASSISTANT
        )
        .order_by("-id")
        .first()
    )
    assert stored is not None
    assert stored.content == reply
