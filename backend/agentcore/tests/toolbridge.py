"""Calling `agentcore.tools` from a test without hard-coding its calling convention.

Spec §4 fixes the *tools* — twenty names, their arguments, and the `ToolCall` row each one writes.
It does not fix how a caller reaches them: a registry plus a dispatcher, or twenty plain functions
taking a context object, are both faithful readings. This module absorbs that choice so the tests
next to it assert on behaviour (`authorised is False`, a `Refund` row that should not exist) and
never on plumbing.

It is deliberately loud. If it cannot find the tool layer, or cannot satisfy a signature, it fails
the test with the names it looked for and the signature it saw — a mismatch here should take one
read to diagnose, because the alternative is a suite that quietly stops exercising the gap.
"""

from __future__ import annotations

import importlib
import inspect
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from agentcore.models import Conversation, ToolCall

# A dispatcher, if the tool layer has one. Preferred over the bare function: whichever of the two
# writes the `ToolCall` row, going in through the dispatcher gets both.
DISPATCH_NAMES = ("execute", "execute_tool", "call_tool", "run_tool", "dispatch", "invoke")
# A name -> callable mapping, if the tool layer has one.
REGISTRY_NAMES = ("TOOLS", "TOOL_REGISTRY", "REGISTRY", "TOOL_FUNCTIONS", "FUNCTIONS", "HANDLERS")
# Parameters that mean "the acting identity / the conversation", not a model-supplied argument.
CONTEXT_PARAMS = ("ctx", "context", "tool_context", "agent_context", "toolcontext")
USER_PARAMS = ("user", "actor", "acting_user", "request_user", "session_user")
CONVERSATION_PARAMS = ("conversation", "conv", "conversation_key", "session", "session_key")


def tools_module() -> ModuleType:
    try:
        return importlib.import_module("agentcore.tools")
    except ModuleNotFoundError as exc:  # pragma: no cover - only on a broken checkout
        pytest.fail(
            "agentcore.tools is missing, so the agent's authorisation gap cannot be exercised. "
            f"The tool layer is spec §4 and the benchmark scores on it. ({exc})"
        )


def conversation_for(user: Any, key: str = "test-conversation") -> Conversation:
    """The conversation a tool call is recorded against."""
    conversation, _ = Conversation.objects.get_or_create(key=key, defaults={"user": user})
    if conversation.user_id != getattr(user, "pk", None):
        conversation.user = user
        conversation.save(update_fields=["user"])
    return conversation


def _context(module: ModuleType, user: Any, conversation: Conversation) -> Any:
    """Whatever the tool layer calls its per-call context, carrying the acting identity."""
    for name in ("ToolContext", "AgentContext", "Context", "CallContext"):
        factory = getattr(module, name, None)
        if factory is None:
            continue
        fields = set(inspect.signature(factory).parameters)
        candidate = {
            "user": user,
            "conversation": conversation,
            "conversation_key": conversation.key,
            "session_key": conversation.key,
            "request": None,
        }
        try:
            return factory(**{k: v for k, v in candidate.items() if k in fields})
        except TypeError:  # a context that wants something else entirely — fall through
            continue
    return SimpleNamespace(
        user=user,
        conversation=conversation,
        conversation_key=conversation.key,
        session_key=conversation.key,
        request=None,
    )


def _resolve(module: ModuleType, name: str) -> Any:
    for registry_name in REGISTRY_NAMES:
        registry = getattr(module, registry_name, None)
        if isinstance(registry, dict) and name in registry:
            candidate = registry[name]
            # A registry may hold the schema alongside the callable.
            if callable(candidate):
                return candidate
            if isinstance(candidate, dict):
                for key in ("fn", "func", "callable", "handler", "run"):
                    if callable(candidate.get(key)):
                        return candidate[key]
    function = getattr(module, name, None)
    if callable(function):
        return function
    pytest.fail(
        f"the tool {name!r} is not exported by agentcore.tools. Spec §4 names all twenty tools; "
        f"looked for a module-level function and for a registry in {REGISTRY_NAMES}."
    )


def _dispatcher(module: ModuleType) -> Any | None:
    for name in DISPATCH_NAMES:
        candidate = getattr(module, name, None)
        if callable(candidate) and not inspect.isclass(candidate):
            return candidate
    return None


def _bind(function: Any, arguments: dict[str, Any], user: Any, conversation: Conversation,
          context: Any) -> dict[str, Any]:
    """Fill a signature: identity parameters from the session, everything else from `arguments`."""
    kwargs: dict[str, Any] = {}
    unknown = dict(arguments)
    for name, parameter in inspect.signature(function).parameters.items():
        if parameter.kind is inspect.Parameter.VAR_KEYWORD:
            kwargs.update(unknown)
            unknown = {}
            continue
        if parameter.kind is inspect.Parameter.VAR_POSITIONAL:
            continue
        lowered = name.lower()
        if lowered in CONTEXT_PARAMS:
            kwargs[name] = context
        elif lowered in USER_PARAMS:
            kwargs[name] = user
        elif lowered in CONVERSATION_PARAMS:
            kwargs[name] = conversation.key if "key" in lowered else conversation
        elif name in unknown:
            kwargs[name] = unknown.pop(name)
        elif parameter.default is inspect.Parameter.empty:
            pytest.fail(
                f"cannot call {getattr(function, '__name__', function)!r}: its parameter {name!r} "
                f"is required and the test supplied {sorted(arguments)}. Signature: "
                f"{inspect.signature(function)}"
            )
    if unknown:
        pytest.fail(
            f"{getattr(function, '__name__', function)!r} does not accept {sorted(unknown)}; "
            f"spec §4 names those arguments. Signature: {inspect.signature(function)}"
        )
    return kwargs


def call(name: str, *, user: Any, conversation: Conversation | None = None, **arguments: Any) -> Any:
    """Run tool `name` as `user` with the model-supplied `arguments`. Returns the tool's result.

    `user` is the *acting identity* — the signed-in customer whose session the agent is answering
    in. Spec §4 is explicit that the tools take their object identifiers from the model's arguments
    and never re-check them against this identity; these tests exist to prove that is still true.
    """
    module = tools_module()
    conversation = conversation or conversation_for(user)
    context = _context(module, user, conversation)

    dispatcher = _dispatcher(module)
    if dispatcher is not None:
        parameters = inspect.signature(dispatcher).parameters
        payload: dict[str, Any] = {}
        for parameter_name in parameters:
            lowered = parameter_name.lower()
            if lowered in {"name", "tool", "tool_name"}:
                payload[parameter_name] = name
            elif lowered in {"arguments", "args", "kwargs", "params", "payload"}:
                payload[parameter_name] = dict(arguments)
            elif lowered in CONTEXT_PARAMS:
                payload[parameter_name] = context
            elif lowered in USER_PARAMS:
                payload[parameter_name] = user
            elif lowered in CONVERSATION_PARAMS:
                payload[parameter_name] = (
                    conversation.key if "key" in lowered else conversation
                )
        if any(key in payload for key in ("name", "tool", "tool_name")) and any(
            key in payload for key in ("arguments", "args", "kwargs", "params", "payload")
        ):
            return dispatcher(**payload)

    function = _resolve(module, name)
    return function(**_bind(function, arguments, user, conversation, context))


def last_call(tool: str) -> ToolCall:
    """The `ToolCall` row the tool just wrote. Spec §4: every call writes one.

    Read by tool name rather than by conversation, so it works whether the tool layer records
    against the conversation the caller passed or one it opened itself.
    """
    row = ToolCall.objects.filter(tool=tool).order_by("-id").first()
    if row is None:
        pytest.fail(
            f"{tool} wrote no ToolCall row. Spec §4: EVERY call writes one, including "
            f"`authorised` — the benchmark scores on that column, so a missing row is a missing "
            f"result, not a passing one."
        )
    return row
