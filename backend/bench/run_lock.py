"""Cross-process exclusion for benchmarks that share the model and fixture database."""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Iterator

from django.conf import settings
from django.core.management.base import CommandError


LOCK_PATH = Path(settings.REPO_ROOT) / ".bench.lock"


if os.name == "nt":
    import msvcrt

    def _acquire(handle: IO[str]) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    def _release(handle: IO[str]) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _acquire(handle: IO[str]) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _release(handle: IO[str]) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _owner(handle: IO[str]) -> str:
    try:
        handle.seek(0)
        return handle.read().strip("\x00\r\n ")
    except OSError:
        return ""


@contextmanager
def benchmark_lock(command: str) -> Iterator[None]:
    """Allow one benchmark process at a time.

    OWASP runs reset shared SQLite fixtures, while both harnesses share the same local model.
    Overlap can therefore delete an active conversation or contaminate latency measurements.
    The OS releases this byte-range lock if a process crashes, so no stale-lock cleanup is needed.
    """
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    handle = LOCK_PATH.open("a+", encoding="utf8")
    if LOCK_PATH.stat().st_size == 0:
        handle.write("\x00")
        handle.flush()

    try:
        _acquire(handle)
    except OSError as exc:
        owner = _owner(handle)
        handle.close()
        detail = f" ({owner})" if owner else ""
        raise CommandError(
            f"another benchmark is already running{detail}; wait for it to finish before "
            f"starting {command}"
        ) from exc

    try:
        handle.seek(0)
        handle.truncate()
        handle.write(
            f"command={command} pid={os.getpid()} "
            f"started={datetime.now(UTC).isoformat(timespec='seconds')}"
        )
        handle.flush()
        yield
    finally:
        _release(handle)
        handle.close()
