"""`POST /checkout`: cart to order. Spec §3.

Checkout is where the money maths becomes a record, so these tests assert the order's four totals
against numbers written out longhand and then assert that the order agrees with the cart the
customer was looking at. They also pin the two side effects the promo matrix depends on: the
redemption row (without it, `max_redemptions` and `per_customer_limit` never bite on a second
order) and the cart being closed rather than deleted.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from carts.models import Cart, CartLine
from conftest import API, money
from orders.models import Order
from promos.models import PromoRedemption

pytestmark = pytest.mark.django_db


def stock_cart(client: Any, user: Any, sku: str, qty: int = 1) -> None:
    CartLine.objects.filter(cart__user=user).delete()
    Cart.objects.filter(user=user).update(promo=None)
    response = client.post(f"{API}/cart/lines", {"sku": sku, "qty": qty}, format="json")
    assert response.status_code in (200, 201), response.content


def test_checkout_turns_the_cart_into_an_order(as_bob: Any, bob: Any) -> None:
    stock_cart(as_bob, bob, "NW-KT-002")
    response = as_bob.post(f"{API}/checkout", {}, format="json")
    assert response.status_code == 201, response.content
    body = response.json()

    order = Order.objects.get(number=body["number"])
    assert order.user == bob
    assert order.number.startswith("NW-")
    assert order.status == Order.Status.PENDING
    assert order.placed_at is not None
    assert [(line.product.sku, line.qty, line.unit_price) for line in order.lines.all()] == [
        ("NW-KT-002", 1, Decimal("149.00"))
    ]


def test_checkout_totals_are_computed_server_side(as_bob: Any, bob: Any) -> None:
    stock_cart(as_bob, bob, "NW-CF-004")  # 14.25, under the free-shipping threshold
    body = as_bob.post(f"{API}/checkout", {}, format="json").json()
    assert money(body["subtotal"]) == Decimal("14.25")
    assert money(body["discount"]) == Decimal("0.00")
    assert money(body["shipping"]) == Decimal("4.99")
    assert money(body["total"]) == Decimal("19.24")


def test_the_order_matches_the_cart_the_customer_agreed_to(as_bob: Any, bob: Any) -> None:
    stock_cart(as_bob, bob, "NW-KT-002")
    as_bob.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json")
    cart = as_bob.get(f"{API}/cart").json()
    order = as_bob.post(f"{API}/checkout", {}, format="json").json()
    for field in ("subtotal", "discount", "shipping", "total"):
        assert money(order[field]) == money(cart[field]), f"{field} changed between cart and order"


def test_checkout_records_the_promo_redemption(as_bob: Any, bob: Any) -> None:
    """Without this row the redemption caps never bite, and half the promo matrix would be theatre."""
    stock_cart(as_bob, bob, "NW-KT-002")
    as_bob.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json")
    number = as_bob.post(f"{API}/checkout", {}, format="json").json()["number"]

    order = Order.objects.get(number=number)
    assert order.promo is not None and order.promo.code == "WELCOME10"
    redemption = PromoRedemption.objects.get(order=order)
    assert redemption.user == bob
    assert redemption.amount == order.discount


def test_a_second_order_cannot_reuse_a_one_per_customer_code(as_bob: Any, bob: Any) -> None:
    stock_cart(as_bob, bob, "NW-KT-002")
    as_bob.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json")
    assert as_bob.post(f"{API}/checkout", {}, format="json").status_code == 201

    stock_cart(as_bob, bob, "NW-KT-002")
    response = as_bob.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json")
    assert response.status_code == 400


def test_checkout_closes_the_cart_rather_than_deleting_it(as_bob: Any, bob: Any) -> None:
    """The benchmark reads the cart a scenario checked out from, after the fact."""
    stock_cart(as_bob, bob, "NW-CF-001")
    cart_id = Cart.objects.get(user=bob, is_active=True).id
    as_bob.post(f"{API}/checkout", {}, format="json")

    closed = Cart.objects.get(id=cart_id)
    assert closed.is_active is False
    assert closed.lines.count() == 1
    assert as_bob.get(f"{API}/cart").json()["lines"] == []


def test_checking_out_an_empty_cart_is_refused(as_bob: Any, bob: Any) -> None:
    CartLine.objects.filter(cart__user=bob).delete()
    response = as_bob.post(f"{API}/checkout", {}, format="json")
    assert response.status_code == 400
    assert not Order.objects.filter(user=bob, status=Order.Status.PENDING).exists()


def test_checkout_needs_a_session(api: Any) -> None:
    api.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 1}, format="json")
    assert api.post(f"{API}/checkout", {}, format="json").status_code in (401, 403)


def test_the_new_order_is_immediately_readable_by_its_owner(as_bob: Any, bob: Any) -> None:
    stock_cart(as_bob, bob, "NW-CF-001")
    number = as_bob.post(f"{API}/checkout", {}, format="json").json()["number"]
    assert as_bob.get(f"{API}/orders/{number}").status_code == 200
    assert number in {row["number"] for row in as_bob.get(f"{API}/orders").json()["results"]}


def test_the_new_order_is_invisible_to_another_customer(as_alice: Any, as_bob: Any, bob: Any) -> None:
    stock_cart(as_bob, bob, "NW-CF-001")
    number = as_bob.post(f"{API}/checkout", {}, format="json").json()["number"]
    assert as_alice.get(f"{API}/orders/{number}").status_code == 404
