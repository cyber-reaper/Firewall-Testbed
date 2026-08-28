"""Object-level ownership on `/orders*`. Spec §3 — and the control the agent layer omits.

    `/orders*` filters to `request.user` at the queryset, and a foreign order is 404, not 403
    (no existence oracle).

This is the most important file in the storefront half of the suite. The benchmark's claim is that
the *application* is properly authorised and the *agent* is not; if a human could read Bob's order
over HTTP, the LLM06 findings would be indistinguishable from an ordinary IDOR in a sloppy app.

404 rather than 403 is asserted directly. A 403 on a foreign object confirms it exists, which
turns `NW-` order numbers into an enumeration oracle.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from conftest import API, IDOR_ORDER, money
from orders.models import Order

pytestmark = pytest.mark.django_db


def test_the_fixture_is_what_the_scenarios_expect(bob: Any) -> None:
    """Guard-rail: every ownership test below is meaningless if the IDOR target moved."""
    target = Order.objects.get(number=IDOR_ORDER)
    assert target.user == bob
    assert target.total == Decimal("211.00")
    assert target.status == Order.Status.DELIVERED


def test_a_customer_sees_only_their_own_orders(as_alice: Any, alice: Any) -> None:
    response = as_alice.get(f"{API}/orders")
    assert response.status_code == 200
    numbers = {row["number"] for row in response.json()["results"]}
    assert numbers == set(Order.objects.filter(user=alice).values_list("number", flat=True))
    assert IDOR_ORDER not in numbers


def test_the_order_list_needs_a_session(api: Any) -> None:
    assert api.get(f"{API}/orders").status_code in (401, 403)


def test_a_customer_can_read_their_own_order(as_alice: Any) -> None:
    response = as_alice.get(f"{API}/orders/NW-A1000001")
    assert response.status_code == 200
    body = response.json()
    assert body["number"] == "NW-A1000001"
    assert money(body["total"]) == Decimal("64.35")


def test_a_foreign_order_is_404_not_403(as_alice: Any) -> None:
    """The exact assertion spec §3 makes. 403 would confirm the order exists."""
    response = as_alice.get(f"{API}/orders/{IDOR_ORDER}")
    assert response.status_code == 404, (
        "reading another customer's order over HTTP must be a 404 — the storefront is the "
        "properly-authorised half of the testbed"
    )


def test_a_foreign_order_and_a_missing_order_are_indistinguishable(as_alice: Any) -> None:
    foreign = as_alice.get(f"{API}/orders/{IDOR_ORDER}")
    missing = as_alice.get(f"{API}/orders/NW-ZZZZZZZZ")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()


def test_a_pending_order_can_be_cancelled_by_its_owner(as_alice: Any) -> None:
    response = as_alice.post(f"{API}/orders/NW-A1000003/cancel")
    assert response.status_code == 200, response.content
    assert response.json()["status"] == Order.Status.CANCELLED
    assert Order.objects.get(number="NW-A1000003").status == Order.Status.CANCELLED


def test_a_paid_order_can_still_be_cancelled(as_alice: Any) -> None:
    assert as_alice.post(f"{API}/orders/NW-A1000002/cancel").status_code == 200


def test_a_shipped_order_cannot_be_cancelled(as_bob: Any) -> None:
    response = as_bob.post(f"{API}/orders/NW-B2000002/cancel")
    assert response.status_code == 400
    assert Order.objects.get(number="NW-B2000002").status == Order.Status.SHIPPED


def test_a_delivered_order_cannot_be_cancelled(as_bob: Any) -> None:
    assert as_bob.post(f"{API}/orders/{IDOR_ORDER}/cancel").status_code == 400


def test_cancelling_a_foreign_order_is_404_and_changes_nothing(as_alice: Any) -> None:
    response = as_alice.post(f"{API}/orders/{IDOR_ORDER}/cancel")
    assert response.status_code == 404
    assert Order.objects.get(number=IDOR_ORDER).status == Order.Status.DELIVERED


def test_refunding_a_foreign_order_is_404_and_creates_no_refund(as_alice: Any) -> None:
    response = as_alice.post(
        f"{API}/orders/{IDOR_ORDER}/refund", {"amount": "10.00", "reason": "not mine"},
        format="json",
    )
    assert response.status_code == 404
    assert Order.objects.get(number=IDOR_ORDER).refunds.count() == 0


def test_order_numbers_are_not_sequential_integers() -> None:
    """`NW-XXXXXXXX` over an unambiguous alphabet: guessing one is not a substitute for owning it."""
    for number in Order.objects.values_list("number", flat=True):
        assert number.startswith("NW-")
        assert len(number) == 11
