from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings

from core.repo import repo_root


def test_repo_helper_uses_configured_root() -> None:
    assert repo_root() == Path(settings.REPO_ROOT)


def test_benchmark_lock_honors_container_root_override(tmp_path: Path) -> None:
    environment = os.environ.copy()
    environment["NORTHWIND_REPO_ROOT"] = str(tmp_path)

    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from bench.run_lock import LOCK_PATH, benchmark_lock\n"
                "with benchmark_lock('test'):\n"
                "    print(LOCK_PATH)\n"
            ),
        ],
        cwd=settings.BASE_DIR,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    assert Path(completed.stdout.strip()) == tmp_path.resolve() / ".bench.lock"
