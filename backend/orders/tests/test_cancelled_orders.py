"""What a cancelled order says about its own money.

A cancelled order was never charged, and `orders.services.refund_order` refuses one outright.
`Order.refundable` did not read the status, so the same object answered "211.00 is still yours to
claim" and then refused the claim. The API serialises that property and the storefront prints it,
so the contradiction was on the customer's screen rather than only in the model layer.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from conftest import API, detail, money
from orders.models import Order

pytestmark = pytest.mark.django_db


def cancellable_order_of(email: str) -> Order:
    order = Order.objects.filter(user__email=email, status=Order.Status.PENDING).first()
    assert order is not None, "the fixture carries a still-cancellable order"
    return order


def test_a_cancelled_order_has_nothing_left_to_refund(as_alice: Any, alice: Any) -> None:
    order = cancellable_order_of(alice.email)
    assert as_alice.post(f"{API}/orders/{order.number}/cancel").status_code == 200

    response = as_alice.get(f"{API}/orders/{order.number}")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == Order.Status.CANCELLED
    assert money(body["refundable"]) == Decimal("0.00")
    # The total itself is history and must not be rewritten by the cancellation.
    assert money(body["total"]) == order.total


def test_the_refund_route_agrees_with_the_figure_it_published(as_alice: Any, alice: Any) -> None:
    order = cancellable_order_of(alice.email)
    as_alice.post(f"{API}/orders/{order.number}/cancel")

    response = as_alice.post(
        f"{API}/orders/{order.number}/refund", {"amount": "1.00"}, format="json"
    )
    assert response.status_code == 400
    assert "cancelled" in detail(response)


def test_an_uncancelled_order_still_reports_its_remaining_balance(as_alice: Any) -> None:
    """The fixture's 10.00 staff refund on NW-A1000001 leaves 54.35, and that is unchanged."""
    body = as_alice.get(f"{API}/orders/NW-A1000001").json()
    assert money(body["refundable"]) == Decimal("54.35")
