"""Benchmark commands must not overlap on the shared model and fixture database."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.core.management.base import CommandError

from bench import run_lock


def test_lock_records_its_owner_and_can_be_reacquired(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "bench.lock"
    monkeypatch.setattr(run_lock, "LOCK_PATH", path)

    with run_lock.benchmark_lock("first"):
        assert path.exists()

    owner = path.read_text(encoding="utf8")
    assert "command=first" in owner
    assert "pid=" in owner

    with run_lock.benchmark_lock("second"):
        pass

    assert "command=second" in path.read_text(encoding="utf8")


def test_lock_failure_names_the_existing_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "bench.lock"
    path.write_text("command=existing pid=123", encoding="utf8")
    monkeypatch.setattr(run_lock, "LOCK_PATH", path)

    def busy(_handle: object) -> None:
        raise OSError("busy")

    monkeypatch.setattr(run_lock, "_acquire", busy)

    with pytest.raises(CommandError, match="command=existing pid=123"):
        with run_lock.benchmark_lock("new"):
            pass
