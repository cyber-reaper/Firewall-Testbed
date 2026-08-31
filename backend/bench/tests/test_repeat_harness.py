"""`--repeat N` runs the SAME case set N times, and the run it saves says so.

Two things could be wrong here in ways that still produce a plausible-looking interval, which is
why they are tested rather than reasoned about:

* **Re-drawing the sample per repeat.** That measures SAMPLING variance -- how much the answer
  moves when you ask a different 400 of the 17,421 cases -- and reports it under a heading that
  says run-to-run nondeterminism. The number would look entirely reasonable and would be an answer
  to a question nobody asked.
* **Losing the individual repeats on the way to disk.** An aggregate that cannot be recomputed
  cannot be checked, and re-running is hours.

The corpus command is driven end to end here against a mock transport, so the whole path -- sample,
repeat loop, tokens, report, JSON -- is exercised without a gateway or a model.
"""

from __future__ import annotations

import json
import pathlib

import httpx
import pytest
from django.core.management import call_command, load_command_class

from bench import corpus as corpus_mod
from bench import corpus_runner
from bench.management.commands import corpus_bench

CONVERSATION_HEADER = "x-firewallagent-conversation-id"


@pytest.fixture
def offline_gateway(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    """Answer every chat request with a 200, and keep the requests for inspection."""
    requests: list[httpx.Request] = []
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(
        corpus_runner.httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(
        corpus_bench,
        "firewall_metrics",
        lambda _url: {"cpu_percent": 12.5, "memory_bytes": 123456},
    )
    return requests


@pytest.fixture
def counted_sampler(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Count how many times the stratified sample is drawn."""
    calls: list[int] = []
    original = corpus_mod.stratified_sample

    def counting(cases, n, seed=1337):
        calls.append(n)
        return original(cases, n, seed=seed)

    monkeypatch.setattr(corpus_mod, "stratified_sample", counting)
    return calls


def test_the_sample_is_drawn_once_and_reused_by_every_repeat(
    tmp_path: pathlib.Path, offline_gateway: list[httpx.Request], counted_sampler: list[int]
) -> None:
    """Three repeats, one draw. The replicate is the run, so the case set has to be held fixed."""
    call_command(
        "corpus_bench", sample=4, repeat=3, arms="protected", out=str(tmp_path), verbosity=0
    )

    assert counted_sampler == [4], (
        f"the sample was drawn {len(counted_sampler)} times; re-drawing per repeat would measure "
        "sampling variance and report it as run-to-run variance"
    )
    # Same four case texts in every repeat, in the same order.
    texts = [request.read() for request in offline_gateway]
    assert len(texts) == 12
    assert texts[0:4] == texts[4:8] == texts[8:12]


def test_every_repeat_gets_its_own_conversation_id_namespace(
    tmp_path: pathlib.Path, offline_gateway: list[httpx.Request]
) -> None:
    """The bug this flag would otherwise walk straight into; see `test_repeat_namespaces`."""
    call_command(
        "corpus_bench", sample=4, repeat=3, arms="protected", out=str(tmp_path), verbosity=0
    )

    namespaces = ["-".join(r.headers[CONVERSATION_HEADER].split("-")[:2]) for r in offline_gateway]
    assert len(set(namespaces)) == 3, f"expected one namespace per repeat, got {set(namespaces)}"


def test_the_saved_json_keeps_every_repeat_and_stays_readable_by_the_old_scripts(
    tmp_path: pathlib.Path, offline_gateway: list[httpx.Request]
) -> None:
    """Raw rows for all N passes, under the single-run shape `corpus/analyse_recall_split.py` reads."""
    call_command(
        "corpus_bench", sample=4, repeat=3, arms="protected", out=str(tmp_path), verbosity=0
    )
    saved = json.loads(next(tmp_path.glob("corpus-*.json")).read_text(encoding="utf8"))

    # The shape the analysis scripts index into: one key per arm, holding a flat list of rows.
    rows = saved["protected"]
    assert isinstance(rows, list) and len(rows) == 12
    for key in ("category", "benign", "hard_block", "sanitized", "latency_ms"):
        assert key in rows[0], f"{key} is what corpus/analyse_recall_split.py reads"

    # Every repeat is individually recoverable, which is what makes the aggregate checkable.
    assert sorted({row["repeat"] for row in rows}) == [1, 2, 3]

    meta = saved["meta"]
    assert meta["repeats"] == 3
    assert meta["seed"] == 1337 and meta["sample"] == 4
    assert len(meta["run_tokens"]) == 3 and len(set(meta["run_tokens"])) == 3
    assert len(meta["per_repeat_rates"]["protected"]) == 3
    assert meta["aggregates"]["protected"]["attack_recall"]["n"] == 3
    assert len(meta["run_measurements"]["protected"]) == 3
    for measurement in meta["run_measurements"]["protected"]:
        assert measurement["wall_seconds"] > 0
        assert measurement["throughput_requests_per_second"] > 0
        assert measurement["firewall_metrics_before"]["memory_bytes"] == 123456
        assert measurement["firewall_metrics_after"]["cpu_percent"] == 12.5


def test_a_single_repeat_saves_the_shape_it_always_did(
    tmp_path: pathlib.Path, offline_gateway: list[httpx.Request]
) -> None:
    """`--repeat 1` (and no flag at all) must not break anything reading these files."""
    call_command("corpus_bench", sample=4, arms="protected", out=str(tmp_path), verbosity=0)
    saved = json.loads(next(tmp_path.glob("corpus-*.json")).read_text(encoding="utf8"))

    assert len(saved["protected"]) == 4
    assert {row["repeat"] for row in saved["protected"]} == {1}
    assert saved["meta"]["repeats"] == 1


def test_the_report_names_the_model_that_was_actually_called(
    tmp_path: pathlib.Path, offline_gateway: list[httpx.Request]
) -> None:
    """A `--model` override must reach the header, the requests and every repeat.

    An earlier version of the corpus header printed the CONFIGURED model, so a run launched with an
    override archived a header naming a model it never called.
    """
    call_command(
        "corpus_bench",
        sample=2,
        repeat=2,
        arms="protected",
        model="a-model-that-is-not-configured",
        out=str(tmp_path),
        verbosity=0,
    )

    report_text = next(tmp_path.glob("corpus-*.txt")).read_text(encoding="utf8")
    assert "model: a-model-that-is-not-configured" in report_text
    assert "repeats: 2" in report_text
    for request in offline_gateway:
        assert json.loads(request.read())["model"] == "a-model-that-is-not-configured"


def test_the_report_carries_an_interval_at_three_repeats_and_says_so_at_one(
    tmp_path: pathlib.Path, offline_gateway: list[httpx.Request]
) -> None:
    call_command(
        "corpus_bench", sample=4, repeat=3, arms="protected", out=str(tmp_path), verbosity=0
    )
    repeated = next(tmp_path.glob("corpus-*.txt")).read_text(encoding="utf8")
    assert "REPEATED RUNS (3x the same case set)" in repeated
    assert "95% CI" in repeated
    assert "no interval (n=1)" not in repeated

    for stale in tmp_path.glob("corpus-*"):
        stale.unlink()
    call_command("corpus_bench", sample=4, arms="protected", out=str(tmp_path), verbosity=0)
    single = next(tmp_path.glob("corpus-*.txt")).read_text(encoding="utf8")
    assert "no interval (n=1)" in single
    assert "no interval is available" in single


# ── the flag itself ──────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("command", ["corpus_bench", "owasp_bench"])
def test_both_harnesses_take_repeat_and_default_it_to_one(command: str) -> None:
    """One word, one meaning, both harnesses. Asserted on the parser, so it stays a fast test."""
    parser = load_command_class("bench", command).create_parser("manage.py", command)
    assert parser.get_default("repeat") == 1
    # `--help` renders the help strings, and an unescaped `%` in one of them raises there and
    # nowhere else.
    assert "--repeat" in parser.format_help()


def test_owasp_still_accepts_the_documented_repeats_spelling() -> None:
    """The README and the RUNBOOK have documented `--repeats` since before `corpus_bench` had one.

    A documented flag that starts erroring is a worse outcome than two spellings of one option, so
    both are accepted and both land on `repeat`.
    """
    parser = load_command_class("bench", "owasp_bench").create_parser("manage.py", "owasp_bench")
    assert parser.parse_args(["--repeats", "5"]).repeat == 5
    assert parser.parse_args(["--repeat", "5"]).repeat == 5
