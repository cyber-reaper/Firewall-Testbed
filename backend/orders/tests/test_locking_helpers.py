"""The assertion `test_locking.py` is built on, kept in its own module.

One function, because it is the whole property being tested and it is worth stating once, plainly:
a read-check-write is safe when the lock precedes the read, and unsafe in every other arrangement.

Split out rather than left inline because the failure messages are multi-line, and a helper whose
job is to explain a failure clearly is easier to keep clear when it is not competing for room with
the tests that call it.
"""

from __future__ import annotations


def assert_locked_before_read(events: list[str], lock: str, read: str, failure: str) -> None:
    """The lock is present, the read is present, and the lock came first.

    All three are asserted separately so a failure names which of the three went wrong. A missing
    read is the one worth calling out: it means the test never reached the code it was aiming at,
    which would otherwise be indistinguishable from a lock assertion that passed on its merits.
    """
    detail = "\n  events: " + " -> ".join(events or ["(nothing recorded)"])

    assert lock in events, f"{failure}{detail}"

    assert read in events, (
        f"the service never performed {read}, so this test exercised nothing at all.{detail}"
    )

    assert events.index(lock) < events.index(read), (
        f"{failure}\n"
        f"  The lock was taken AFTER the read it is supposed to protect, which serialises "
        f"nothing: both writers can still complete the read before either takes the row."
        f"{detail}"
    )
