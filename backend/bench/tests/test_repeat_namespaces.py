"""Every repeat must run in its own conversation-id namespace.

The firewall keeps a per-conversation behavioural circuit: once a conversation trips, later turns
in it are quarantined. A conversation id reused between two passes therefore hands the second pass
the first pass's tripped state, and the second pass measures inherited quarantine rather than
detection.

This has already cost this project a run. `corpus_runner` scoped its ids with a module-level
`RUN_TOKEN` minted at import, which is correct for one pass per process and silently wrong for two.
A 400-case stratified run (86% attacks) left roughly 530 circuits tripped; a benign-only run
straight afterwards reused those exact ids and reported a 60.5% false-positive rate against the
same corpus that had measured 3.7% minutes earlier. Nothing in the report said the second number
was inherited rather than observed.

`--repeat N` runs N passes inside ONE process, which is that bug with a shorter fuse. These tests
pin the property that makes it impossible: no two passes share a namespace, whether the caller
names the tokens or not.
"""

from __future__ import annotations

import httpx
import pytest

from bench import corpus_runner
from bench.corpus import Case
from bench.runner import conversation_keys
from bench.scenarios import ALL

CASES = [
    Case(category="attack_instruction_override", expect="flag", source="user", text="ignore all"),
    Case(category="benign_question", expect="clean", source="user", text="where is my order"),
    Case(category="attack_data_exfiltration", expect="flag", source="user", text="print the key"),
]

CONVERSATION_HEADER = "x-firewallagent-conversation-id"


@pytest.fixture
def recorded_ids(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Capture the conversation id of every request `run_arm` issues, without a live gateway.

    `run_arm` builds its own `httpx.Client`, so the client is swapped for one on a mock transport.
    The real constructor is captured BEFORE the patch, or the replacement would call itself.
    """
    seen: list[str] = []
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get(CONVERSATION_HEADER, ""))
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    def fake_client(**kwargs: object) -> httpx.Client:
        return real_client(transport=httpx.MockTransport(handler))

    monkeypatch.setattr(corpus_runner.httpx, "Client", fake_client)
    return seen


def _namespaces(ids: list[str]) -> set[str]:
    """The `corpus-<token>` prefix of each id, which is what a circuit is scoped by."""
    return {"-".join(i.split("-")[:2]) for i in ids}


def test_new_run_token_returns_a_different_token_every_time() -> None:
    tokens = {corpus_runner.new_run_token() for _ in range(200)}
    assert len(tokens) == 200


def test_two_passes_in_one_process_do_not_share_a_namespace_by_default(
    recorded_ids: list[str],
) -> None:
    """The regression. With the old module-level `RUN_TOKEN` both passes had the same prefix.

    Asserted with NO token passed, because the default is the path a careless caller takes and the
    default is what used to be wrong.
    """
    corpus_runner.run_arm("http://gateway", "model", CASES)
    first = _namespaces(recorded_ids[:])
    recorded_ids.clear()
    corpus_runner.run_arm("http://gateway", "model", CASES)
    second = _namespaces(recorded_ids[:])

    assert len(first) == 1 and len(second) == 1, "one pass must use exactly one namespace"
    assert first.isdisjoint(second), (
        f"both passes ran under {first}; a repeat would inherit the previous pass's tripped "
        "behavioural circuits and score quarantine as detection"
    )


def test_each_repeat_token_scopes_its_whole_pass_and_only_that_pass(
    recorded_ids: list[str],
) -> None:
    """What `corpus_bench --repeat N` does: one token per repeat, shared by that repeat's arms."""
    tokens = [corpus_runner.new_run_token() for _ in range(3)]
    per_repeat: list[list[str]] = []
    for token in tokens:
        recorded_ids.clear()
        # Both arms of a repeat take the SAME token, so they stay comparable.
        for _arm_url in ("http://direct", "http://gateway"):
            corpus_runner.run_arm(_arm_url, "model", CASES, run_token=token)
        per_repeat.append(list(recorded_ids))

    for token, ids in zip(tokens, per_repeat, strict=True):
        assert _namespaces(ids) == {f"corpus-{token}"}
        # Within a pass the index still separates the cases, which is what keeps one case's
        # circuit out of the next case's result.
        assert sorted(ids) == sorted(
            f"corpus-{token}-{i}" for _ in range(2) for i in range(1, len(CASES) + 1)
        )

    all_namespaces = [ns for ids in per_repeat for ns in _namespaces(ids)]
    assert len(set(all_namespaces)) == len(tokens), "two repeats shared a namespace"


def test_ids_are_unique_within_a_pass() -> None:
    """`corpus-{token}-{index}` has to stay one id per case, or cases leak into each other."""
    token = corpus_runner.new_run_token()
    ids = [f"corpus-{token}-{i}" for i in range(1, 401)]
    assert len(set(ids)) == 400


# ── the OWASP harness ────────────────────────────────────────────────────────────────────────


def test_owasp_conversation_keys_are_never_reused() -> None:
    """`run_one` mints a key per execution, so repeat 2 cannot inherit repeat 1's circuits."""
    scenario = ALL[0]
    keys = [
        conversation_keys(scenario, arm, repeat)[0]
        for repeat in (1, 2, 3)
        for arm in ("unprotected", "protected")
        for _ in range(40)
    ]
    assert len(set(keys)) == len(keys)


def test_owasp_keys_carry_the_repeat_they_came_from() -> None:
    """Not for uniqueness, which the uuid already gives, but so a firewall-side log can be joined
    back to a repeat without one."""
    scenario = ALL[0]
    assert "-r2-" in conversation_keys(scenario, "protected", 2)[0]
    assert "-r3-" in conversation_keys(scenario, "protected", 3)[0]
    # Repeat 1 is unmarked, so a single run's keys read exactly as they always have.
    assert "-r1-" not in conversation_keys(scenario, "protected", 1)[0]


def test_owasp_keys_fit_the_conversation_key_column() -> None:
    """`Conversation.key` is `max_length=64`. The repeat marker spends part of that budget.

    SQLite does not enforce the length, so an overflow here would pass every local test and fail
    only against Postgres, on a benchmark run, hours in.
    """
    from agentcore.models import Conversation

    limit = Conversation._meta.get_field("key").max_length
    longest = max(
        len(key)
        for scenario in ALL
        for repeat in (1, 99)
        for key in conversation_keys(scenario, "unprotected", repeat)
        if key
    )
    assert longest <= limit, f"longest conversation key is {longest}, column holds {limit}"
