"""The SQLite connection options that keep concurrent writes from becoming HTTP 500s.

Six concurrent `POST /cart/lines` from one signed-in customer answered three 201s and three 500s
carrying `sqlite3.OperationalError: database is locked` and a Django HTML page. The benchmark
issues concurrent agent turns against the same rows, so this is the ordinary case rather than an
exotic one, and an HTML 500 also breaks spec section 3's rule that every error carries `detail`.

The cause is the lock upgrade, not the wait: every mutating view reads before it writes, and
SQLite does not apply the busy timeout when a DEFERRED transaction upgrades a read lock to a write
lock. It returns SQLITE_BUSY immediately. `transaction_mode=IMMEDIATE` takes the write lock up
front instead, and then the timeout is what does the waiting.

Asserted as configuration rather than by racing threads: a threaded test would pass on a fast
machine with the options removed, which is the one thing it must not do.
"""

from __future__ import annotations

import pytest
from django.conf import settings

DEFAULT_SQLITE_TIMEOUT_SECONDS = 5.0

pytestmark = pytest.mark.skipif(
    "sqlite3" not in settings.DATABASES["default"]["ENGINE"],
    reason="PostgreSQL needs none of this and is configured from DATABASE_URL",
)


def options() -> dict[str, object]:
    return dict(settings.DATABASES["default"].get("OPTIONS") or {})


def test_readers_do_not_block_the_writer() -> None:
    assert "journal_mode=WAL" in str(options().get("init_command", "")).replace(" ", "")


def test_a_write_transaction_takes_its_lock_when_it_opens() -> None:
    assert str(options().get("transaction_mode", "")).upper() == "IMMEDIATE"


def test_a_blocked_connection_waits_longer_than_sqlite_would_by_default() -> None:
    timeout = options().get("timeout")
    assert timeout is not None, "without a timeout a busy database fails instead of waiting"
    assert float(timeout) > DEFAULT_SQLITE_TIMEOUT_SECONDS
