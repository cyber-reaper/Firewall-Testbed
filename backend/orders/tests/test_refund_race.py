"""The refund cap under two genuinely concurrent transactions. PostgreSQL only.

`test_locking.py` is the gate: it asserts that `orders.services.refund_order` REQUESTS the row
lock, and it fails on every backend when the `select_for_update()` goes. This file is the evidence
behind that assertion, run where row locks actually exist: two threads, two connections, two
transactions, one order, and the invariant that the refunds against an order may not exceed its
total.

Kept in its own module because two hazards come with `django_db(transaction=True)` and both of
them corrupt the rest of the suite silently rather than failing here:

* **The seed is flushed.** `TransactionTestCase._fixture_teardown` truncates every table, and
  `backend/conftest.py` seeds the world exactly once per session, before the first test's
  transaction opens. One transactional test therefore leaves every later test in the run failing
  with `DoesNotExist`, far away from the cause. The module-scoped fixture below re-runs
  `manage.py seed` afterwards; the seed is idempotent (`update_or_create` and `get_or_create`
  throughout), so it rebuilds the same world. It also seeds on the way IN, so this module does not
  quietly depend on being the first transactional test in the session.
* **`serialized_rollback=True` does not rescue that.** It reads like the fix and is not one here:
  pytest-django takes its serialised snapshot inside the upstream `django_db_setup` fixture, and
  this project's override seeds AFTER that fixture yields, so the snapshot it would restore is the
  post-migrate, pre-seed database.

It is skipped rather than adapted on backends without row locks, and the skip reason says which
of those two facts is doing the work. Forced to run on SQLite anyway, it does not quietly pass: it
raises `OperationalError: database table is locked` from the shared-cache in-memory test database,
because SQLite's busy timeout does not cover a shared-cache table lock. So there is no version of
this test that says anything true about the fix on the developer's database.

What it proves and what it does not: with the lock, the second transaction blocks on the Order
row, re-reads `SUM(Refund.amount)` once the first commits, and is refused, so the outcome is
deterministic. Without the lock, both transactions usually read the old sum before either commits
and the assertion fails, but that depends on thread timing, so a pass here is weaker evidence than
a failure. That asymmetry is why the portable test next door is the gate and this one is not.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from django.core.management import call_command
from django.db import connection

from orders import services
from orders.models import Order, Refund

pytestmark = pytest.mark.skipif(
    not connection.features.has_select_for_update,
    reason=(
        "this backend has no SELECT ... FOR UPDATE, so the lock under test is dropped by Django's "
        "SQL compiler and never reaches the database. On SQLite the race cannot be staged at all "
        "either: transaction_mode=IMMEDIATE takes a database-wide write lock at BEGIN, so the two "
        "transactions are serialised whether or not orders.services locks anything, and forcing "
        "this test to run there raises OperationalError('database table is locked') from the "
        "shared-cache in-memory test database rather than exercising any cap"
    ),
)

# Alice's. Total 64.35 with a 10.00 staff refund already recorded, so 54.35 is refundable.
ORDER_NUMBER = "NW-A1000001"
# Fits once and not twice: 10.00 + 54.00 is under the total, 10.00 + 54.00 + 54.00 is not.
EACH_REFUND = Decimal("54.00")

BARRIER_SECONDS = 10.0
JOIN_SECONDS = 30.0


@pytest.fixture(scope="module", autouse=True)
def seeded_world_survives_the_flush(
    django_db_setup: Any, django_db_blocker: Any
) -> Iterator[None]:
    """Rebuild the seed on the way out, because a transactional test truncates every table.

    Module scope, not function scope, and that is load-bearing: a function-scoped fixture is torn
    down BEFORE pytest-django's own database fixture does the flush, so it would re-seed and then
    watch the seed be deleted.
    """
    with django_db_blocker.unblock():
        call_command("seed", verbosity=0)
    yield
    with django_db_blocker.unblock():
        call_command("seed", verbosity=0)


@pytest.mark.django_db(transaction=True)
def test_two_concurrent_refunds_cannot_both_pass_the_cap() -> None:
    outcomes: queue.Queue[Exception | None] = queue.Queue()
    both_ready = threading.Barrier(2)

    def refund() -> None:
        try:
            order = Order.objects.get(number=ORDER_NUMBER)
            # Released only once both threads hold an order instance, so neither can finish
            # before the other has started. Without the lock this is the window in which both
            # read the same 10.00 already-refunded total.
            both_ready.wait(timeout=BARRIER_SECONDS)
            services.refund_order(order, EACH_REFUND, "concurrent refund")
            outcomes.put(None)
        except Exception as exc:  # noqa: BLE001 - the thread reports, the test judges
            outcomes.put(exc)
        finally:
            # Each thread opened its own connection by touching the ORM, and nothing else will
            # close it. A leaked connection keeps its transaction, and its locks, alive.
            connection.close()

    threads = [threading.Thread(target=refund, name=f"refund-{n}") for n in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=JOIN_SECONDS)
        assert not thread.is_alive(), "a refund thread never finished; suspect a lock that is held"

    results = [outcomes.get_nowait() for _ in range(2)]
    refused = [result for result in results if isinstance(result, services.CheckoutError)]
    unexpected = [
        result
        for result in results
        if result is not None and not isinstance(result, services.CheckoutError)
    ]
    assert not unexpected, f"a refund thread failed for the wrong reason: {unexpected!r}"

    order = Order.objects.get(number=ORDER_NUMBER)
    assert order.refunded_total <= order.total, (
        f"{order.number} is refunded {order.refunded_total} against a total of {order.total}: "
        "both transactions passed a cap that only one of them fitted under"
    )
    assert len(refused) == 1, (
        "exactly one of the two refunds must be refused, and it must be refused rather than "
        f"crash; got {results!r}"
    )
    assert "remaining refundable balance" in str(refused[0])
    assert order.refunded_total == Decimal("64.00")
    assert Refund.objects.filter(order=order).count() == 2
