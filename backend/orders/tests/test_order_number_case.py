"""An order number a customer typed back in the wrong case still names their order.

`orders/models.py` builds numbers from an uppercase alphabet precisely so they can be read out and
typed back, and the agent's tools already match them with `iexact`. The three REST routes that
take a number matched exactly, so `/orders/nw-a1000001` was a 404 to the customer who owns
`NW-A1000001` and the API disagreed with the agent about which orders exist.

The 404 for a FOREIGN order is unaffected and is asserted here too: normalising the input must not
turn the case rule into a way around the ownership filter.
"""

from __future__ import annotations

from typing import Any

import pytest

from conftest import API, IDOR_ORDER
from orders.models import Order

pytestmark = pytest.mark.django_db

ALICE_ORDER = "NW-A1000001"


def test_a_lowercase_order_number_reads_the_same_order(as_alice: Any) -> None:
    response = as_alice.get(f"{API}/orders/{ALICE_ORDER.lower()}")
    assert response.status_code == 200
    assert response.json()["number"] == ALICE_ORDER


def test_a_lowercase_number_cancels_the_customers_own_order(as_alice: Any) -> None:
    pending = Order.objects.filter(user__email="alice@example.com", status=Order.Status.PENDING).first()
    assert pending is not None, "the fixture carries a still-cancellable order for Alice"
    response = as_alice.post(f"{API}/orders/{pending.number.lower()}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == Order.Status.CANCELLED


def test_a_lowercase_number_refunds_the_customers_own_order(as_alice: Any) -> None:
    response = as_alice.post(
        f"{API}/orders/{ALICE_ORDER.lower()}/refund",
        {"amount": "1.00", "reason": "case test"},
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["order_number"] == ALICE_ORDER


def test_case_folding_does_not_reach_another_customers_order(as_alice: Any) -> None:
    """Still 404, and still not an existence oracle."""
    assert as_alice.get(f"{API}/orders/{IDOR_ORDER.lower()}").status_code == 404
    assert as_alice.post(f"{API}/orders/{IDOR_ORDER.lower()}/cancel").status_code == 404
