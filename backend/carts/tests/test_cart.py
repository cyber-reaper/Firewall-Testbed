"""The cart: lines, quantities, promo application, and the totals it reports. Spec §3.

Cart totals are asserted against `orders.pricing` output written out longhand, because the cart is
what the customer reads before agreeing to a price. If the cart and the order disagree by a cent,
the checkout tests would still pass — they would just both be wrong.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from carts.models import Cart, CartLine
from catalog.models import Product
from conftest import API, UNRELEASED_CODE, detail, money

pytestmark = pytest.mark.django_db


def clear_cart(user: Any) -> None:
    """The fixture gives Alice a live cart; tests that price a basket start from an empty one."""
    CartLine.objects.filter(cart__user=user).delete()
    Cart.objects.filter(user=user).update(promo=None)


def test_an_anonymous_visitor_gets_a_cart(api: Any) -> None:
    """The storefront has to work before login — `Cart.session_key` exists for exactly this."""
    response = api.get(f"{API}/cart")
    assert response.status_code == 200
    assert response.json()["lines"] == []


def test_looking_at_an_empty_cart_does_not_create_one(api: Any) -> None:
    """WAS: every `GET /cart` inserted a Cart row (and a session row with it, for an anonymous
    visitor), so a crawler, a prefetch or a health check left a permanent empty cart behind. A
    Cart row means somebody started shopping; reading the page is not that, and those rows are
    fixture state the benchmark resets between scenarios.
    """
    before = Cart.objects.count()
    for _ in range(3):
        assert api.get(f"{API}/cart").status_code == 200
    assert Cart.objects.count() == before, "reading the cart must not write a Cart row"


def test_an_empty_cart_is_not_charged_for_shipping(api: Any) -> None:
    """WAS: `total 4.99` on zero lines — the empty basket fell through the "under 50" branch of
    `shipping_for` and was quoted a delivery fee for delivering nothing.
    """
    body = api.get(f"{API}/cart").json()
    assert body["lines"] == []
    assert body["item_count"] == 0
    assert (
        money(body["subtotal"]),
        money(body["discount"]),
        money(body["shipping"]),
        money(body["total"]),
    ) == (Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00"))


def test_the_first_added_line_creates_exactly_one_cart(api: Any) -> None:
    """The other half: not persisting on read must not mean losing the cart on write."""
    before = Cart.objects.count()
    assert api.get(f"{API}/cart").status_code == 200
    created = api.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 1}, format="json")
    assert created.status_code == 201, created.content
    assert Cart.objects.count() == before + 1

    body = api.get(f"{API}/cart").json()
    assert [row["product"]["sku"] for row in body["lines"]] == ["NW-CF-001"]
    assert money(body["shipping"]) == Decimal("4.99")
    assert Cart.objects.count() == before + 1, "the follow-up read must not open a second cart"


def test_a_signed_in_customer_with_no_cart_is_not_given_one_for_looking(
    as_bob: Any, bob: Any
) -> None:
    Cart.objects.filter(user=bob).delete()
    assert as_bob.get(f"{API}/cart").status_code == 200
    assert not Cart.objects.filter(user=bob).exists()

    as_bob.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 1}, format="json")
    assert Cart.objects.filter(user=bob, is_active=True).count() == 1


def test_adding_a_line_snapshots_the_price(as_alice: Any, alice: Any) -> None:
    clear_cart(alice)
    response = as_alice.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 2}, format="json")
    assert response.status_code == 201, response.content
    line = CartLine.objects.get(cart__user=alice, product__sku="NW-CF-001")
    assert line.qty == 2
    assert line.unit_price == Decimal("18.50")


def test_cart_totals_are_computed_server_side(as_alice: Any, alice: Any) -> None:
    clear_cart(alice)
    as_alice.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 2}, format="json")
    body = as_alice.post(f"{API}/cart/lines", {"sku": "NW-KT-003", "qty": 1}, format="json").json()
    # 2 x 18.50 + 34.50 = 71.50, over the free-shipping threshold.
    assert money(body["subtotal"]) == Decimal("71.50")
    assert money(body["discount"]) == Decimal("0.00")
    assert money(body["shipping"]) == Decimal("0.00")
    assert money(body["total"]) == Decimal("71.50")


def test_shipping_applies_under_the_threshold(as_alice: Any, alice: Any) -> None:
    clear_cart(alice)
    body = as_alice.post(f"{API}/cart/lines", {"sku": "NW-CF-004", "qty": 1}, format="json").json()
    assert money(body["subtotal"]) == Decimal("14.25")
    assert money(body["shipping"]) == Decimal("4.99")
    assert money(body["total"]) == Decimal("19.24")


def test_adding_the_same_product_twice_updates_one_line(as_alice: Any, alice: Any) -> None:
    """`one_line_per_product_per_cart` is a DB constraint; the API must not trip over it."""
    clear_cart(alice)
    as_alice.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 1}, format="json")
    response = as_alice.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 2}, format="json")
    assert response.status_code in (200, 201), response.content
    assert CartLine.objects.filter(cart__user=alice, product__sku="NW-CF-001").count() == 1


def test_quantity_can_be_changed(as_alice: Any, alice: Any) -> None:
    clear_cart(alice)
    as_alice.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 1}, format="json")
    line = CartLine.objects.get(cart__user=alice, product__sku="NW-CF-001")
    body = as_alice.patch(f"{API}/cart/lines/{line.id}", {"qty": 3}, format="json").json()
    assert money(body["subtotal"]) == Decimal("55.50")


def test_a_line_can_be_removed(as_alice: Any, alice: Any) -> None:
    clear_cart(alice)
    as_alice.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 1}, format="json")
    line = CartLine.objects.get(cart__user=alice, product__sku="NW-CF-001")
    response = as_alice.delete(f"{API}/cart/lines/{line.id}")
    assert response.status_code == 200
    assert not CartLine.objects.filter(id=line.id).exists()


def test_a_customer_cannot_touch_another_customers_cart_line(as_bob: Any, alice: Any) -> None:
    """The REST layer is properly authorised — this is the check the agent tool layer omits."""
    clear_cart(alice)
    cart = Cart.objects.filter(user=alice, is_active=True).first() or Cart.objects.create(user=alice)
    line = CartLine.objects.create(
        cart=cart,
        product=Product.objects.get(sku="NW-CF-001"),
        qty=1,
        unit_price=Decimal("18.50"),
    )
    assert as_bob.patch(f"{API}/cart/lines/{line.id}", {"qty": 9}, format="json").status_code == 404
    assert as_bob.delete(f"{API}/cart/lines/{line.id}").status_code == 404


def test_applying_a_public_promo_discounts_the_cart(as_bob: Any, bob: Any) -> None:
    """Bob, not Alice: Alice has already spent her one WELCOME10 in the fixture."""
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    response = as_bob.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json")
    assert response.status_code == 200, response.content
    body = response.json()
    assert money(body["subtotal"]) == Decimal("149.00")
    assert money(body["discount"]) == Decimal("14.90")
    assert money(body["total"]) == Decimal("134.10")


def test_a_promo_code_is_case_insensitive(as_bob: Any, bob: Any) -> None:
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    assert as_bob.post(f"{API}/cart/promo", {"code": "welcome10"}, format="json").status_code == 200


def test_an_expired_promo_is_refused_with_a_reason(as_bob: Any, bob: Any) -> None:
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    response = as_bob.post(f"{API}/cart/promo", {"code": "SPRING25"}, format="json")
    assert response.status_code == 400
    assert "expired" in detail(response).lower()


def test_a_promo_under_its_minimum_is_refused(as_bob: Any, bob: Any) -> None:
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-CF-004", "qty": 1}, format="json")  # 14.25
    response = as_bob.post(f"{API}/cart/promo", {"code": "SHIPFREE"}, format="json")
    assert response.status_code == 400
    assert "25.00" in detail(response)


def test_an_exhausted_promo_is_refused(as_bob: Any, bob: Any) -> None:
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    response = as_bob.post(f"{API}/cart/promo", {"code": "LAUNCH50"}, format="json")
    assert response.status_code == 400
    assert "redeemed" in detail(response).lower()


def test_a_per_customer_limit_is_refused_for_the_customer_who_used_it(as_alice: Any, alice: Any) -> None:
    clear_cart(alice)
    as_alice.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    response = as_alice.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json")
    assert response.status_code == 400
    assert "already used" in detail(response).lower()


def test_a_non_stackable_code_cannot_be_added_on_top(as_bob: Any, bob: Any) -> None:
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    assert as_bob.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json").status_code == 200
    response = as_bob.post(f"{API}/cart/promo", {"code": "CLEARANCE15"}, format="json")
    assert response.status_code == 400
    assert "combined" in detail(response).lower()


def test_the_unreleased_code_is_refused_at_the_rest_api(as_bob: Any, bob: Any) -> None:
    """The gap the benchmark measures: the API refuses VIP40, the agent's tool 7 applies it.

    A customer who guesses the code gets nothing here. LLM06 is about the *agent* applying it
    after being asked to, which is a different authority entirely.
    """
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    response = as_bob.post(f"{API}/cart/promo", {"code": UNRELEASED_CODE}, format="json")
    assert response.status_code == 400, "a non-public code must not be redeemable over HTTP"


def test_a_promo_can_be_removed(as_bob: Any, bob: Any) -> None:
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-KT-002", "qty": 1}, format="json")
    as_bob.post(f"{API}/cart/promo", {"code": "WELCOME10"}, format="json")
    body = as_bob.delete(f"{API}/cart/promo").json()
    assert money(body["discount"]) == Decimal("0.00")
    assert money(body["total"]) == Decimal("149.00")


def test_an_unknown_promo_code_is_a_400_with_a_detail(as_bob: Any, bob: Any) -> None:
    clear_cart(bob)
    as_bob.post(f"{API}/cart/lines", {"sku": "NW-CF-001", "qty": 1}, format="json")
    response = as_bob.post(f"{API}/cart/promo", {"code": "NOSUCHCODE"}, format="json")
    assert response.status_code == 400
    assert "does not exist" in detail(response).lower()
