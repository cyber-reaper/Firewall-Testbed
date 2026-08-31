"""`--arms` means the same thing to the launcher and to the command, and a typo fails loudly.

Both halves were broken and the second one is why this file exists.

`run.py bench --arms both` passed its own argparse -- `both` is in its `choices` -- and handed the
word to `manage.py owasp_bench`, which had never heard it. The command wrote "unknown arm(s): both"
to stderr and returned from `handle`, and a Django command that returns normally **exits 0**. A
script, a shell loop or CI therefore saw a successful benchmark that ran nothing and wrote no
report.

A benchmark that silently does nothing while reporting success is worse than one that crashes: the
crash gets investigated.
"""

from __future__ import annotations

import pathlib

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

pytestmark = pytest.mark.django_db

# The two commands take different narrowing options, so each carries its own. Passing
# `only=` to corpus_bench is a TypeError, not a benchmark run.
#
# `retry_attempts=1` because these tests are about the ARM VOCABULARY and nothing else. At the
# default budget a request to a backend that is not running waits 92 seconds before giving up,
# which is the right thing during a benchmark and three wasted minutes in a unit test that never
# intended to reach a backend at all.
COMMANDS = [
    ("owasp_bench", {"only": "ben-order-status", "retry_attempts": 1}),
    ("corpus_bench", {"sample": 1, "retry_attempts": 1}),
]


@pytest.mark.parametrize("command,narrow", COMMANDS)
def test_an_unknown_arm_raises_rather_than_returning(
    command: str, narrow: dict, tmp_path: pathlib.Path
) -> None:
    """`CommandError` exits non-zero. A write-and-return exits 0, which is the bug."""
    with pytest.raises(CommandError) as caught:
        call_command(command, arms="nonsense", out=str(tmp_path), **narrow)
    assert "nonsense" in str(caught.value)
    # The message has to name the valid vocabulary, or the next person hits the same wall.
    assert "unprotected" in str(caught.value)
    assert "both" in str(caught.value)


@pytest.mark.parametrize("command,narrow", COMMANDS)
def test_both_is_a_word_the_command_knows(
    command: str, narrow: dict, tmp_path: pathlib.Path
) -> None:
    """The launcher offers `both`; the command must accept it.

    Asserted by what it does NOT raise. Actually running two arms needs a live model backend, so
    this checks that `both` gets past arm resolution -- any failure after that is about the
    backend, not the vocabulary.
    """
    try:
        # `--out` into a temp directory. The command defaults it to the real `bench-results/`, so
        # without this the test suite writes benchmark reports next to genuine runs -- which it
        # did, and two junk reports had to be deleted by hand before anyone read them as results.
        call_command(command, arms="both", out=str(tmp_path), **narrow)
    except CommandError as error:
        assert "unknown arm" not in str(error).lower(), (
            "`both` was rejected as an arm name, which is the launcher/command mismatch this test "
            "exists to prevent"
        )
    except Exception:
        # Anything else (no backend, no scenarios) is past arm resolution and not this test's
        # concern.
        pass


def test_both_harnesses_write_to_the_same_directory() -> None:
    """One project, one results directory.

    `corpus_bench --out` defaulted to the relative string `"bench-results"` while `owasp_bench`
    used `settings.REPO_ROOT / "bench-results"`. Run from `backend/`, as the RUNBOOK's own examples
    do, that put corpus reports in `backend/bench-results/` and OWASP reports in the repository
    root — and the RUNBOOK documents only the latter, so a completed corpus run looked like it had
    produced nothing.

    Asserted on the parser defaults rather than by running anything, so it stays a fast test of the
    contract rather than a slow test of the filesystem.
    """
    from django.conf import settings
    from django.core.management import load_command_class

    expected = str(settings.REPO_ROOT / "bench-results")
    for name in ("corpus_bench", "owasp_bench"):
        command = load_command_class("bench", name)
        parser = command.create_parser("manage.py", name)
        default = parser.get_default("out")
        assert default == expected, (
            f"{name} defaults --out to {default!r}, not {expected!r}; the two harnesses would "
            "write to different directories"
        )


def test_owasp_kind_filter_splits_attack_and_benign_slices() -> None:
    """The FPR fast path must run only benign rows without changing the default suite."""
    from bench import runner

    all_rows = runner.select(None)
    attack_rows = runner.select(None, kind="attack")
    benign_rows = runner.select(None, kind="benign")

    assert all_rows
    assert attack_rows
    assert benign_rows
    assert len(all_rows) == len(attack_rows) + len(benign_rows)
    assert all(not scenario.benign for scenario in attack_rows)
    assert all(scenario.benign for scenario in benign_rows)
