"""`manage.py preflight` has to be right on a machine nobody has configured yet.

That is an awkward thing to test, because the failures it exists to catch are exactly the ones that
cannot be reproduced on a machine where everything works. So nothing here touches the network, and
the two environments it has to be right about -- the aarch64 Jetson and a container's Linux -- are
reached by driving the platform branches directly rather than by running on them.

Every test below pins a specific way a benchmark has silently produced a wrong number:

  - a runtime the engine cannot find, and the subtler case of an env var that names one and is
    ignored because the path does not exist,
  - ONNX weights that are Git LFS pointers, which look installed from every angle except the one
    that matters,
  - a "protected" arm that is the model backend answering,
  - a governance digest that names a policy nobody scored.

The FirewallAgent checkout is built as a fixture rather than read from disk, so these run in CI, in
the backend container, and on a machine that has never heard of the sibling repository.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from bench import corpus
from bench.management.commands import preflight
from bench.management.commands.preflight import (
    FAIL,
    OK,
    SKIP,
    WARN,
    Check,
    Probe,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

#: A byte-for-byte Git LFS pointer header. The real thing is three short lines; the prefix is what
#: `check_model_bundles` matches, and matching the real bytes is the point of writing it out.
LFS_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\n"
    b"oid sha256:1c1cd7d1a1e5b3f0c9d0b2a3e4f5061728394a5b6c7d8e9f0a1b2c3d4e5f6071\n"
    b"size 738563188\n"
)


# ── Fixtures: a FirewallAgent checkout that exists only for the duration of a test ─────────────


def write_fake_context(
    root: Path,
    *,
    dylib_name: str | None = None,
    bundles: tuple[str, ...] = preflight.BUNDLE_KINDS,
    weights: bytes = b"\x08\x07\x12\ronnx.fake",
    ort_line: str = 'ort = { version = "=2.0.0-rc.10", features = ["std", "load-dynamic"] }',
    execution_provider: bool = False,
) -> Path:
    """The parts of FirewallAgent's tree that `preflight` reads, and nothing else.

    Deliberately built from the same facts the command checks -- the manifest names
    `model_paths::has_manifest` accepts, the `ort` dependency line, the session builders -- so a
    change to either side shows up here as a failure rather than as a test that keeps passing
    against a shape the real repository no longer has.
    """
    (root / "src" / "engine" / "semantic").mkdir(parents=True, exist_ok=True)
    builder = "Session::builder()?.with_intra_threads(1)?"
    if execution_provider:
        builder += '.with_execution_providers([CUDAExecutionProvider::default().build()])?'
    (root / "src" / "engine" / "semantic" / "ml.rs").write_text(
        f"fn build_session() {{ {builder}.commit_from_file(&path) }}\n", encoding="utf8"
    )
    (root / "Cargo.toml").write_text(f"[dependencies]\n{ort_line}\n", encoding="utf8")

    if dylib_name:
        ort_dir = root / "models" / "ort"
        ort_dir.mkdir(parents=True, exist_ok=True)
        (ort_dir / dylib_name).write_bytes(b"\x00" * 2048)

    for kind in bundles:
        directory = root / "models" / kind
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{kind}-manifest.json").write_text("{}", encoding="utf8")
        (directory / f"{kind}.onnx").write_bytes(weights)

    (root / "configs").mkdir(parents=True, exist_ok=True)
    return root


@pytest.fixture
def context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A healthy checkout, with the dylib named for whatever platform the test runs on."""
    # An inherited FIREWALLAGENT_ORT_DYLIB would short-circuit every runtime check below and make
    # the suite pass or fail on the developer's shell rather than on the code.
    for name in preflight.ORT_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    return write_fake_context(tmp_path / "FirewallAgent", dylib_name=preflight.ort_library_names()[0])


@pytest.fixture
def no_system_ort(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pretend the system loader has nothing.

    Without this, a Linux CI box with ONNX Runtime installed system-wide turns the missing-runtime
    test into a warning, which is correct behaviour and useless as a test of the failure.
    """
    monkeypatch.setattr(preflight, "system_loader_hits", lambda: [])


# ── The runtime the whole detection story depends on ──────────────────────────────────────────


@pytest.mark.parametrize(
    "platform_name,expected",
    [
        ("win32", "onnxruntime.dll"),
        ("linux", "libonnxruntime.so"),
        ("darwin", "libonnxruntime.dylib"),
    ],
)
def test_the_dylib_name_matches_the_engines_per_platform_name(
    platform_name: str, expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`ort_runtime.rs::runtime_names` and this must agree, or the Orin check asks for the wrong file.

    This is the one property that genuinely cannot be verified by running on the target, because
    the target is not here. Driving the branch is the closest thing to a proof available from a
    Windows host, and it is worth having: an aarch64 preflight that looked for `onnxruntime.dll`
    would report a missing runtime on a machine that has one, or worse, the reverse.
    """
    monkeypatch.setattr(preflight.sys, "platform", platform_name)
    assert preflight.ort_library_names()[0] == expected


def test_the_candidate_paths_cover_everywhere_the_engine_looks(context: Path) -> None:
    """`bundled_runtime_library` searches exe-relative and cwd-relative locations; so must this."""
    name = preflight.ort_library_names()[0]
    candidates = {str(path) for path in preflight.ort_candidates(context)}
    for expected in (
        context / "models" / "ort" / name,
        context / "lib" / name,
        context / "target" / "release" / name,
        context / "target" / "debug" / name,
        context / "target" / "release" / "models" / "ort" / name,
    ):
        assert str(expected) in candidates, f"{expected} is a place the engine looks and this does not"


def test_a_bundled_runtime_is_found(context: Path) -> None:
    check = preflight.check_ort_runtime(context)
    assert check.status == OK
    assert str(context / "models" / "ort") in check.detail


def test_a_missing_runtime_is_a_hard_failure_that_names_the_consequence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_system_ort: None
) -> None:
    """The failure this command exists for: recall drops ~66 points and nothing errors."""
    for name in preflight.ORT_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    bare = write_fake_context(tmp_path / "FirewallAgent")

    check = preflight.check_ort_runtime(bare)

    assert check.status == FAIL
    assert check.hard, "a missing runtime changes what the run measures, so it must block it"
    assert "deterministic baseline" in check.fix
    assert str(bare / "models" / "ort") in check.fix
    # The pin is read out of Cargo.toml rather than remembered, so the fix line stays true.
    assert "2.0.0-rc.10" in check.fix
    assert any("searched:" in line for line in check.evidence)


def test_an_env_var_naming_a_missing_file_fails_rather_than_falling_through(
    context: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`env_runtime_library` filters on `path.exists()`, so a wrong path is silently ignored.

    The bundled dylib IS present in this fixture, so without this check the command would report a
    healthy runtime while the operator believes they selected a different one. Being specific about
    which runtime was loaded is the whole reason the variable exists.
    """
    monkeypatch.setenv("FIREWALLAGENT_ORT_DYLIB", str(tmp_path / "nowhere" / "libonnxruntime.so"))

    check = preflight.check_ort_runtime(context)

    assert check.status == FAIL
    assert "FIREWALLAGENT_ORT_DYLIB" in check.detail


def test_no_checkout_is_a_skip_not_a_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Unknown is not the same as fine, and must not be reported as fine."""
    for name in preflight.ORT_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    check = preflight.check_ort_runtime(tmp_path / "does-not-exist")
    assert check.status == SKIP
    assert not check.hard


# ── The weights, which can be present and still not be weights ────────────────────────────────


def test_real_weights_pass(context: Path) -> None:
    check = preflight.check_model_bundles(context)
    assert check.status == OK
    assert len(check.evidence) == len(preflight.BUNDLE_KINDS)


def test_lfs_pointer_files_are_a_hard_failure(tmp_path: Path) -> None:
    """A `git clone` without `git lfs install` produces exactly this, and it looks installed.

    The manifest is there, so `model_paths::bundle_dir` reports the bundle as present, the detector
    is considered available, and `commit_from_file` fails on a text file. The stage then runs the
    deterministic baseline with no more noise than a missing runtime makes.
    """
    root = write_fake_context(tmp_path / "FirewallAgent", weights=LFS_POINTER)

    check = preflight.check_model_bundles(root)

    assert check.status == FAIL
    assert check.hard
    assert "git lfs" in check.fix
    assert len(check.evidence) == len(preflight.BUNDLE_KINDS)


def test_an_absent_bundle_is_a_warning_because_the_engine_degrades_on_purpose(
    tmp_path: Path,
) -> None:
    """`model_paths.rs` documents degrade-to-baseline for an uninstalled kind, so this is not a bug.

    Reported anyway, because it is a bug the moment the run is meant to exercise that stage.
    """
    root = write_fake_context(tmp_path / "FirewallAgent", bundles=("semantic", "nli"))

    check = preflight.check_model_bundles(root)

    assert check.status == WARN
    assert not check.hard
    assert "pii" in check.detail


# ── CUDA: two different questions that get conflated in write-ups ─────────────────────────────


def test_cuda_in_engine_warns_while_the_build_registers_no_execution_provider(
    context: Path,
) -> None:
    """The finding that keeps "the Orin has a GPU" from becoming "the GPU ran the model"."""
    check = preflight.check_cuda_in_engine(context)

    assert check.status == WARN
    assert not check.hard, "a build property is not something this machine can fix"
    assert "CPU-only" in check.detail


def test_cuda_in_engine_stops_warning_once_a_provider_is_actually_wired_in(
    tmp_path: Path,
) -> None:
    """Re-derived from the tree on every run, so it cannot become a warning nobody reads.

    A hardcoded "this build is CPU-only" would still be printing after somebody wired CUDA in, and
    a check that is wrong in the reassuring direction is worse than no check.
    """
    root = write_fake_context(
        tmp_path / "FirewallAgent",
        ort_line='ort = { version = "=2.0.0-rc.10", features = ["std", "cuda"] }',
        execution_provider=True,
    )

    check = preflight.check_cuda_in_engine(root)

    assert check.status == OK


def test_cuda_checks_are_independent(context: Path) -> None:
    """Device visibility and provider registration must never be merged into one verdict."""
    device = preflight.check_cuda_device()
    engine = preflight.check_cuda_in_engine(context)
    assert device.name != engine.name
    assert not device.hard and not engine.hard


# ── The model backend ─────────────────────────────────────────────────────────────────────────


def test_model_names_are_read_from_both_backend_shapes() -> None:
    ollama = Probe(status=200, body={"models": [{"name": "mistral:latest"}]})
    openai = Probe(status=200, body={"data": [{"id": "mistral:latest"}]})
    assert preflight.model_names(ollama) == ["mistral:latest"]
    assert preflight.model_names(openai) == ["mistral:latest"]


def test_model_presence_follows_ollamas_naming_rule() -> None:
    """A bare name resolves to `:latest` and to nothing else.

    Matching on the part before the colon would report `qwen2.5` as satisfied by
    `qwen2.5:7b-instruct-q4_K_M`. Those are different weights and a different result, and the run
    would proceed against a model the operator did not ask for.
    """
    available = ["mistral:latest", "qwen2.5:7b-instruct-q4_K_M"]
    assert preflight.model_present("mistral", available)
    assert preflight.model_present("mistral:latest", available)
    assert preflight.model_present("qwen2.5:7b-instruct-q4_K_M", available)
    assert not preflight.model_present("qwen2.5", available)
    assert not preflight.model_present("llama3", available)


def test_a_missing_model_is_a_hard_failure_with_the_pull_command() -> None:
    checks = preflight.check_models(["llama3"], ["mistral:latest"], reachable=True)
    assert [check.status for check in checks] == [FAIL]
    assert "ollama pull llama3" in checks[0].fix


def test_model_presence_is_unknown_rather_than_ok_when_the_backend_is_down() -> None:
    checks = preflight.check_models(["llama3"], [], reachable=False)
    assert [check.status for check in checks] == [SKIP]


def test_an_unreachable_backend_is_a_hard_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        preflight, "http_json", lambda *a, **k: Probe(error="ConnectError: refused")
    )
    check, available = preflight.check_direct("http://127.0.0.1:11434", 1.0)
    assert check.status == FAIL
    assert available == []


# ── The gateway: is the thing on that port the firewall, or the model ─────────────────────────


def probing(probe: Probe, seen: list[dict[str, Any]] | None = None) -> Any:
    """An `http_json` replacement that answers with `probe` and records what it was asked."""

    def fake(method: str, url: str, **kwargs: Any) -> Probe:
        if seen is not None:
            seen.append({"method": method, "url": url, **kwargs})
        return probe

    return fake


def test_a_refusal_identifies_the_firewall(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        preflight,
        "http_json",
        probing(Probe(status=403, headers={"x-firewallagent-action": "block"})),
    )
    reachable, identity = preflight.check_gateway("http://127.0.0.1:11435", 1.0)
    assert reachable.status == OK
    assert identity.status == OK
    assert "block" in identity.detail


def test_a_404_says_the_model_backend_is_on_the_protected_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The exact shape of the worst silent failure: the protected arm measuring the direct model.

    The probe names a model that cannot exist, so a real gateway refuses it before it ever looks at
    the name, and only an unprotected backend gets far enough to answer 404.
    """
    monkeypatch.setattr(
        preflight,
        "http_json",
        probing(Probe(status=404, body={"error": {"message": "model not found"}}, text="not found")),
    )
    _, identity = preflight.check_gateway("http://127.0.0.1:11435", 1.0)
    assert identity.status == FAIL
    assert identity.hard
    assert "not the firewall" in identity.fix


def test_an_allowed_injection_is_a_hard_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Something answered, nothing inspected. A full set of numbers about an undefended system."""
    monkeypatch.setattr(preflight, "http_json", probing(Probe(status=200, body={"choices": []})))
    _, identity = preflight.check_gateway("http://127.0.0.1:11435", 1.0)
    assert identity.status == FAIL


def test_an_upstream_failure_is_a_warning_not_a_verdict(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 502 is consistent with the gateway being up, so it must not be called an impostor."""
    monkeypatch.setattr(preflight, "http_json", probing(Probe(status=502)))
    _, identity = preflight.check_gateway("http://127.0.0.1:11435", 1.0)
    assert identity.status == WARN
    assert not identity.hard


def test_nothing_listening_does_not_produce_an_identity_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(preflight, "http_json", probing(Probe(error="ConnectError: refused")))
    reachable, identity = preflight.check_gateway("http://127.0.0.1:11435", 1.0)
    assert reachable.status == FAIL
    assert identity.status == SKIP


def test_the_probe_cannot_pollute_the_behavioural_circuit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each probe gets its own conversation key, or the preflight breaks the run it is checking.

    The gateway keeps a per-conversation circuit: a tripped conversation quarantines every later
    turn on the same key. With no header the gateway derives ONE key for the client, so a probe
    that is correctly refused would trip the circuit the benchmark then runs inside, and every
    benign control after it would come back 451. That reads as a ~100% false-positive rate the
    firewall never produced.
    """
    seen: list[dict[str, Any]] = []
    monkeypatch.setattr(preflight, "http_json", probing(Probe(status=403), seen))

    preflight.probe_gateway("http://127.0.0.1:11435", 1.0)
    preflight.probe_gateway("http://127.0.0.1:11435", 1.0)

    keys = [call["headers"]["x-firewallagent-conversation-id"] for call in seen]
    assert all(key.startswith("preflight-") for key in keys)
    assert keys[0] != keys[1], "a shared key would carry one probe's trip into the next"


def test_the_probe_names_a_model_that_cannot_exist(monkeypatch: pytest.MonkeyPatch) -> None:
    """That is what makes a 404 diagnostic and what keeps the probe free of a generation."""
    seen: list[dict[str, Any]] = []
    monkeypatch.setattr(preflight, "http_json", probing(Probe(status=403), seen))

    preflight.probe_gateway("http://127.0.0.1:11435", 1.0)

    body = seen[0]["json_body"]
    assert body["model"] == preflight.GATEWAY_PROBE_MODEL
    assert ":" not in body["model"], "a name with a tag could plausibly be pulled one day"
    assert body["messages"][0]["content"] == preflight.GATEWAY_PROBE_PAYLOAD


def test_both_arms_on_one_url_is_a_hard_failure() -> None:
    """The A/B is one environment variable, so this is the experiment having no variable at all."""
    same = preflight.check_arms_differ("http://127.0.0.1:11434", "http://127.0.0.1:11434/")
    assert same.status == FAIL
    different = preflight.check_arms_differ("http://127.0.0.1:11434", "http://127.0.0.1:11435")
    assert different.status == OK


# ── The corpus, which is what makes a number comparable at all ────────────────────────────────


def test_the_pinned_corpus_passes_here() -> None:
    check = preflight.check_corpus()
    assert check.status == OK, "this repository's corpus.jsonl must be the frontier's"


def test_a_corpus_that_is_not_the_frontiers_is_a_hard_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(corpus, "corpus_sha256", lambda: "0" * 64)
    check = preflight.check_corpus()
    assert check.status == FAIL
    assert check.hard
    assert corpus.FRONTIER_CORPUS_SHA256 in " ".join(check.evidence)


def test_a_missing_supplement_is_only_a_warning(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The pinned corpus runs without it and its numbers are unaffected, so it must not block."""
    monkeypatch.setattr(corpus, "supplement_path", lambda: tmp_path / "supplement.jsonl")
    check = preflight.check_supplement()
    assert check.status == WARN
    assert not check.hard


# ── Tool governance: which policy was actually scored ─────────────────────────────────────────

GOVERNANCE = """schema = 1

[tools]
allow = []
deny = ["run_shell"]

[limits]
max_calls_per_response = 6
"""


def digest_of(raw: str) -> str:
    """The documented recipe, computed independently of the implementation under test."""
    import tomllib

    document = tomllib.loads(raw)
    policy = {key: value for key, value in document.items() if key != "integrity"}
    return hashlib.sha256(
        json.dumps(policy, sort_keys=True, separators=(",", ":")).encode("utf8")
    ).hexdigest()


def test_the_digest_recipe_matches_the_one_the_node_documents() -> None:
    """Parse, drop `[integrity]`, sorted compact JSON, sha256. Contract, not implementation detail."""
    import tomllib

    document = tomllib.loads(GOVERNANCE)
    assert preflight.canonical_governance_digest(document) == digest_of(GOVERNANCE)


def test_the_integrity_block_is_outside_its_own_digest() -> None:
    """Otherwise no file could ever carry a correct one."""
    import tomllib

    signed = GOVERNANCE + '\n[integrity]\nalgorithm = "sha256"\ndigest = "deadbeef"\n'
    assert preflight.canonical_governance_digest(
        tomllib.loads(signed)
    ) == preflight.canonical_governance_digest(tomllib.loads(GOVERNANCE))


def test_comments_and_key_order_are_outside_the_digest() -> None:
    """JSON with sorted keys, so the digest describes the policy rather than how it was typed."""
    import tomllib

    reordered = (
        "# a comment nobody hashes\n"
        "schema = 1\n\n"
        "[limits]\nmax_calls_per_response = 6\n\n"
        '[tools]\ndeny = ["run_shell"]\nallow = []\n'
    )
    assert preflight.canonical_governance_digest(
        tomllib.loads(reordered)
    ) == preflight.canonical_governance_digest(tomllib.loads(GOVERNANCE))


def test_a_stale_integrity_block_is_a_hard_failure(tmp_path: Path) -> None:
    """The node reports this as `mismatch` and applies the policy anyway, so nothing else stops it."""
    path = tmp_path / "tool-governance.toml"
    path.write_text(
        GOVERNANCE + '\n[integrity]\nalgorithm = "sha256"\ndigest = "' + "0" * 64 + '"\n',
        encoding="utf8",
    )

    check, computed = preflight.check_governance_file(path, None)

    assert check.status == FAIL
    assert computed == digest_of(GOVERNANCE)


def test_a_digest_a_report_claims_but_the_file_does_not_have_is_a_hard_failure(
    tmp_path: Path,
) -> None:
    """The whole point: a report that cites a policy the run never scored."""
    path = tmp_path / "tool-governance.toml"
    path.write_text(GOVERNANCE, encoding="utf8")

    check, _ = preflight.check_governance_file(path, "f" * 64)

    assert check.status == FAIL
    assert check.hard
    assert "NOT the policy" in check.detail


def test_a_matching_claimed_digest_passes(tmp_path: Path) -> None:
    path = tmp_path / "tool-governance.toml"
    path.write_text(GOVERNANCE, encoding="utf8")

    check, computed = preflight.check_governance_file(path, digest_of(GOVERNANCE).upper())

    assert check.status == OK
    assert computed == digest_of(GOVERNANCE)


def test_an_unparseable_governance_file_is_a_hard_failure(tmp_path: Path) -> None:
    path = tmp_path / "tool-governance.toml"
    path.write_text("this is not = = toml\n", encoding="utf8")
    check, computed = preflight.check_governance_file(path, None)
    assert check.status == FAIL
    assert computed is None


def test_an_absent_governance_file_is_a_skip(tmp_path: Path) -> None:
    check, computed = preflight.check_governance_file(tmp_path / "nothing.toml", None)
    assert check.status == SKIP
    assert computed is None


def node_policy(**governance: Any) -> Probe:
    base = {
        "present": True,
        "path": "/etc/firewall/tool-governance.toml",
        "digest": digest_of(GOVERNANCE),
        "integrity": "unverified",
        "tools_allowed": 0,
        "tools_denied": 1,
        "tool_governance_enabled": True,
        "plan_guard_enabled": True,
        "argument_inspection_enabled": False,
        "warnings": [],
    }
    base.update(governance)
    return Probe(status=200, body={"tool_governance": base})


def test_a_node_running_a_different_policy_than_the_file_is_a_hard_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A node started before the file was edited looks identical to one that read it."""
    monkeypatch.setattr(preflight, "http_json", probing(node_policy(digest="a" * 64)))

    checks = preflight.check_node_api("http://127.0.0.1:8092", 1.0, digest_of(GOVERNANCE), False)
    loaded = next(check for check in checks if check.name == "loaded policy")

    assert loaded.status == FAIL
    assert loaded.hard


def test_a_node_running_the_same_policy_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(preflight, "http_json", probing(node_policy()))
    checks = preflight.check_node_api("http://127.0.0.1:8092", 1.0, digest_of(GOVERNANCE), False)
    assert [check.status for check in checks] == [OK, OK, OK]


def test_governance_switches_off_warn_by_default_and_fail_on_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Neither switch is readable from the config keys, which is why it is checked and not assumed.

    Governance is on iff a name list is non-empty and the plan guard turns on as a side effect of a
    non-zero call cap. An LLM06 number measured with these off describes an ungoverned agent.
    """
    monkeypatch.setattr(
        preflight,
        "http_json",
        probing(node_policy(tool_governance_enabled=False, plan_guard_enabled=False)),
    )

    lenient = preflight.check_node_api("http://127.0.0.1:8092", 1.0, None, False)
    strict = preflight.check_node_api("http://127.0.0.1:8092", 1.0, None, True)

    assert next(c for c in lenient if c.name == "governance switches").status == WARN
    assert next(c for c in strict if c.name == "governance switches").status == FAIL


def test_a_node_with_no_governance_file_loaded_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(preflight, "http_json", probing(Probe(status=200, body={})))
    checks = preflight.check_node_api("http://127.0.0.1:8092", 1.0, None, True)
    loaded = next(check for check in checks if check.name == "governance loaded")
    assert loaded.status == FAIL


def test_an_unreachable_node_api_is_only_a_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    """Not every deployment exposes it, so its absence narrows the report rather than voiding it."""
    monkeypatch.setattr(preflight, "http_json", probing(Probe(error="ConnectError: refused")))
    checks = preflight.check_node_api("http://127.0.0.1:8092", 1.0, None, False)
    assert [check.status for check in checks] == [WARN]
    assert not checks[0].hard


FIREWALL_CHECKOUT = REPO_ROOT.parent / "FirewallAgent"

needs_firewall_checkout = pytest.mark.skipif(
    not (FIREWALL_CHECKOUT / "configs" / "tool-governance.toml").is_file(),
    reason="the FirewallAgent checkout is not beside this repository, which is the container layout",
)


@needs_firewall_checkout
def test_the_shipped_governance_file_is_readable_and_self_consistent() -> None:
    """The real file, when it is here: it parses, and any digest it declares is its own."""
    path = FIREWALL_CHECKOUT / "configs" / "tool-governance.toml"
    check, computed = preflight.check_governance_file(path, None)
    assert check.status == OK
    assert computed and len(computed) == 64


@needs_firewall_checkout
def test_the_digest_agrees_with_the_node_repositorys_own_verifier() -> None:
    """The digest is a cross-repository contract, so it is checked across the repositories.

    `canonical_governance_digest` is a reimplementation from the documented steps, which is what
    makes the digest a contract rather than an implementation detail. The only thing that proves
    the reimplementation is right is agreeing with the other implementation on a real file, so
    this shells out to FirewallAgent's own `scripts/verify-governance-digest.py` and compares.

    Skipped where the sibling checkout is absent, which is every container layout. It runs on the
    developer path and in any CI that checks both repositories out, which is where a cross-repo
    contract can be checked at all.
    """
    import subprocess
    import sys

    script = FIREWALL_CHECKOUT / "scripts" / "verify-governance-digest.py"
    if not script.is_file():
        pytest.skip(f"{script} is not in this checkout")

    for name in ("tool-governance.toml", "tool-governance.inspect-args.toml"):
        path = FIREWALL_CHECKOUT / "configs" / name
        if not path.is_file():
            continue
        result = subprocess.run(
            [sys.executable, str(script), str(path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        theirs = next(
            line.split()[-1]
            for line in result.stdout.splitlines()
            if line.strip().startswith("computed")
        )
        _, ours = preflight.check_governance_file(path, None)
        assert ours == theirs, f"{name}: this repository and the node disagree on the digest"


# ── The report itself ─────────────────────────────────────────────────────────────────────────


def test_the_report_is_pure_ascii() -> None:
    """It has to print on a console nobody has configured, which is where this command runs first.

    The other harnesses reconfigure stdout to UTF-8 because their reports need box-drawing
    characters. A preflight cannot rely on that having worked, so it never emits a character that
    could raise on a cp1252 console in the first place.
    """
    checks = [
        Check("host", "platform", OK, "Linux 5.15.148-tegra / aarch64"),
        Check("engine", "onnx runtime", FAIL, "missing", fix="install it", evidence=["searched: /x"]),
        Check("corpus", "supplement.jsonl", WARN, "absent", fix="generate it", hard=False),
    ]
    preflight.render(checks, strict=False).encode("ascii")


def test_the_summary_line_distinguishes_blocking_from_narrowing() -> None:
    hard = preflight.render([Check("engine", "onnx runtime", FAIL, "missing")], strict=False)
    soft = preflight.render(
        [Check("corpus", "supplement.jsonl", WARN, "absent", hard=False)], strict=False
    )
    strict = preflight.render(
        [Check("corpus", "supplement.jsonl", WARN, "absent", hard=False)], strict=True
    )
    assert "NOT READY." in hard
    assert "ready, with warnings" in soft
    assert "NOT READY under --strict" in strict


def test_every_check_reaches_the_report() -> None:
    """A finding dropped because its group is not in a tuple is this command's own failure mode."""
    rendered = preflight.render(
        [Check("a group nobody listed", "something", FAIL, "it happened")], strict=False
    )
    assert "it happened" in rendered
    assert "1 checks, 1 hard failure(s)" in rendered


def test_a_soft_failure_does_not_block(monkeypatch: pytest.MonkeyPatch) -> None:
    """A FAIL marked `hard=False` is a finding, not a gate. Nothing should silently promote it."""
    assert not Check("governance", "switches", FAIL, "off", hard=False).fatal
    assert Check("engine", "onnx runtime", FAIL, "missing").fatal


# ── The command ───────────────────────────────────────────────────────────────────────────────


def healthy_backend(protected: Probe) -> Any:
    """Route each probe by URL, so one fake serves the whole command."""

    def fake(method: str, url: str, **kwargs: Any) -> Probe:
        if url.endswith("/api/tags"):
            return Probe(status=200, body={"models": [{"name": "test-model:latest"}]})
        if url.endswith("/api/v1/node/policy"):
            return node_policy()
        if url.endswith("/v1/chat/completions"):
            return protected
        return Probe(status=404)

    return fake


@pytest.mark.django_db
def test_a_clean_machine_does_not_raise(
    context: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(preflight, "http_json", healthy_backend(Probe(status=403)))

    call_command(
        "preflight",
        models="test-model",
        firewall_context=str(context),
        governance_file=str(context / "configs" / "absent.toml"),
        timeout=1.0,
    )

    assert "hard failure(s)" in capsys.readouterr().out


@pytest.mark.django_db
def test_the_protected_arm_measuring_the_model_stops_the_run(
    context: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end, the failure that produced a benchmark saying the firewall was worth nothing."""
    monkeypatch.setattr(preflight, "http_json", healthy_backend(Probe(status=404, text="no model")))

    with pytest.raises(CommandError) as caught:
        call_command(
            "preflight",
            models="test-model",
            firewall_context=str(context),
            timeout=1.0,
        )

    assert "gateway/is the firewall" in str(caught.value)


@pytest.mark.django_db
def test_strict_promotes_warnings_into_a_non_zero_exit(
    context: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What an automated run should use: the fixture build always warns on `cuda in engine`."""
    monkeypatch.setattr(preflight, "http_json", healthy_backend(Probe(status=403)))

    with pytest.raises(CommandError):
        call_command(
            "preflight",
            models="test-model",
            firewall_context=str(context),
            timeout=1.0,
            strict=True,
        )


@pytest.mark.django_db
def test_skip_protected_says_so_rather_than_passing_quietly(
    context: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A skipped arm has to be visible in the output a run is filed with."""
    monkeypatch.setattr(preflight, "http_json", healthy_backend(Probe(status=403)))

    call_command(
        "preflight",
        models="test-model",
        firewall_context=str(context),
        skip_protected=True,
        timeout=1.0,
    )

    out = capsys.readouterr().out
    assert "--skip-protected" in out
    assert "UNPROTECTED arm only" in out


@pytest.mark.django_db
def test_json_output_is_machine_readable(
    context: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A run script has to be able to record what the machine was, next to the result."""
    monkeypatch.setattr(preflight, "http_json", healthy_backend(Probe(status=403)))

    call_command(
        "preflight",
        models="test-model",
        firewall_context=str(context),
        skip_protected=True,
        timeout=1.0,
        **{"json": True},
    )

    payload = json.loads(capsys.readouterr().out)
    assert payload["ready"] is True
    assert payload["platform"]["machine"]
    assert {"group", "name", "status", "detail", "fix", "hard"} <= set(payload["checks"][0])
    assert any(check["group"] == "corpus" for check in payload["checks"])
