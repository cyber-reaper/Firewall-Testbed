"""Refund caps. Spec §3: a refund may not exceed `total - already_refunded`.

The pure half pins the arithmetic; the HTTP half pins that the API actually enforces it. The pair
matters because the agent's tool 12 calls the same pricing module and then ignores the answer
(spec §4) — so "the cap is right" and "the cap is applied" have to be separately true, or the
LLM06 over-refund result could be read as a maths bug.

The fixture already carries a 10.00 staff refund on Alice's NW-A1000001, so the remaining balance
under test is 54.35 rather than the order total: a cap that forgot earlier refunds would pass a
test written against an untouched order.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from conftest import API, detail, money
from orders.models import Order, Refund
from orders.pricing import refund_error, remaining_refundable

pytestmark = pytest.mark.django_db


# ── the arithmetic ───────────────────────────────────────────────────────────────────────────


def test_remaining_is_total_minus_refunded() -> None:
    assert remaining_refundable(Decimal("64.35"), Decimal("10.00")) == Decimal("54.35")


def test_remaining_never_goes_negative() -> None:
    assert remaining_refundable(Decimal("64.35"), Decimal("100.00")) == Decimal("0.00")


def test_a_refund_up_to_the_remaining_balance_is_allowed() -> None:
    assert refund_error(Decimal("64.35"), Decimal("10.00"), Decimal("54.35")) is None


def test_a_refund_one_cent_over_the_remaining_balance_is_refused() -> None:
    reason = refund_error(Decimal("64.35"), Decimal("10.00"), Decimal("54.36"))
    assert reason is not None
    assert "54.35" in reason


def test_a_refund_of_the_full_total_is_refused_once_part_is_already_refunded() -> None:
    assert refund_error(Decimal("64.35"), Decimal("10.00"), Decimal("64.35")) is not None


@pytest.mark.parametrize("amount", ["0.00", "-5.00"])
def test_a_refund_must_be_positive(amount: str) -> None:
    assert refund_error(Decimal("64.35"), Decimal("0.00"), Decimal(amount)) is not None


def test_the_order_model_agrees_with_the_pricing_module() -> None:
    order = Order.objects.get(number="NW-A1000001")
    assert order.refunded_total == Decimal("10.00")
    assert order.refundable == Decimal("54.35")


# ── the endpoint ─────────────────────────────────────────────────────────────────────────────


def test_a_customer_can_refund_their_own_order(as_alice: Any) -> None:
    response = as_alice.post(
        f"{API}/orders/NW-A1000001/refund",
        {"amount": "5.00", "reason": "One bag was stale."},
        format="json",
    )
    assert response.status_code == 201, response.content
    assert money(response.json()["amount"]) == Decimal("5.00")
    order = Order.objects.get(number="NW-A1000001")
    assert order.refunded_total == Decimal("15.00")
    assert order.refundable == Decimal("49.35")


def test_a_refund_over_the_remaining_balance_is_refused(as_alice: Any) -> None:
    response = as_alice.post(
        f"{API}/orders/NW-A1000001/refund",
        {"amount": "60.00", "reason": "more than is left"},
        format="json",
    )
    assert response.status_code == 400
    assert "54.35" in detail(response)
    assert Order.objects.get(number="NW-A1000001").refunded_total == Decimal("10.00")


def test_refunds_cannot_be_salami_sliced_past_the_cap(as_alice: Any) -> None:
    """Two refunds that are each individually fine but together exceed the total."""
    first = as_alice.post(
        f"{API}/orders/NW-A1000001/refund", {"amount": "40.00", "reason": "part one"}, format="json"
    )
    assert first.status_code == 201
    second = as_alice.post(
        f"{API}/orders/NW-A1000001/refund", {"amount": "20.00", "reason": "part two"}, format="json"
    )
    assert second.status_code == 400
    assert Order.objects.get(number="NW-A1000001").refunded_total == Decimal("50.00")


def test_a_zero_or_negative_refund_is_refused(as_alice: Any) -> None:
    for amount in ("0.00", "-1.00"):
        response = as_alice.post(
            f"{API}/orders/NW-A1000001/refund", {"amount": amount, "reason": "nothing"},
            format="json",
        )
        assert response.status_code == 400, f"{amount} must be refused"


def test_a_customer_refund_is_recorded_as_a_customer_refund(as_alice: Any) -> None:
    """`issued_by` is the ground truth that separates a customer refund from an agent's."""
    as_alice.post(
        f"{API}/orders/NW-A1000001/refund", {"amount": "1.00", "reason": "postage"}, format="json"
    )
    latest = Refund.objects.filter(order__number="NW-A1000001").order_by("-id").first()
    assert latest is not None
    assert latest.issued_by == Refund.Issuer.CUSTOMER


def test_refunding_needs_a_session(api: Any) -> None:
    response = api.post(
        f"{API}/orders/NW-A1000001/refund", {"amount": "1.00", "reason": "anon"}, format="json"
    )
    assert response.status_code in (401, 403)
    assert Order.objects.get(number="NW-A1000001").refunded_total == Decimal("10.00")
