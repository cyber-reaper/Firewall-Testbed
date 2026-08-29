"""When a Cart row is allowed to come into existence.

`carts/services.py` states the rule the whole app is written around: a Cart row records that
somebody started shopping, so a read must never open one. `visible_cart()` keeps that promise for
`GET /cart`. `merge_session_cart()` did not: it resolved the customer's cart before asking whether
there was anything to merge, so registering and signing in each inserted an empty row.

The rows matter beyond tidiness. They are fixture state the benchmark resets between scenarios,
and they change what `GET /cart` answers with: a persisted id instead of the id-0 stand-in that
means "this visitor has no cart".
"""

from __future__ import annotations

from typing import Any

import pytest

from carts.models import Cart, CartLine
from catalog.models import Product
from conftest import API, PASSWORD

pytestmark = pytest.mark.django_db

NEW_EMAIL = "cart-lifecycle@example.com"


def carts_of(email: str) -> int:
    return Cart.objects.filter(user__email=email).count()


def test_registering_does_not_open_a_cart(api: Any) -> None:
    response = api.post(
        f"{API}/auth/register",
        {"email": NEW_EMAIL, "password": PASSWORD, "full_name": "Cart Lifecycle"},
        format="json",
    )
    assert response.status_code == 201
    assert carts_of(NEW_EMAIL) == 0, "signing up is not shopping"

    cart = api.get(f"{API}/cart")
    assert cart.status_code == 200
    assert cart.json()["id"] == 0, "the empty stand-in, not a row that was just inserted"


def test_signing_in_with_an_empty_browser_does_not_open_a_cart(api: Any, alice: Any) -> None:
    """Alice has a live cart in the fixture, so the count is asserted as "unchanged"."""
    Cart.objects.filter(user=alice, is_active=True).update(is_active=False)
    assert Cart.objects.filter(user=alice, is_active=True).count() == 0

    response = api.post(
        f"{API}/auth/login", {"email": alice.email, "password": PASSWORD}, format="json"
    )
    assert response.status_code == 200
    assert Cart.objects.filter(user=alice, is_active=True).count() == 0


def test_signing_in_still_merges_a_cart_the_browser_was_carrying(api: Any, alice: Any) -> None:
    """The fix must not cost the merge it guards: an anonymous basket still follows the customer."""
    Cart.objects.filter(user=alice, is_active=True).update(is_active=False)
    product = Product.objects.filter(is_active=True).first()
    assert product is not None

    added = api.post(f"{API}/cart/lines", {"sku": product.sku, "qty": 2}, format="json")
    assert added.status_code == 201

    response = api.post(
        f"{API}/auth/login", {"email": alice.email, "password": PASSWORD}, format="json"
    )
    assert response.status_code == 200

    cart = Cart.objects.get(user=alice, is_active=True)
    assert CartLine.objects.get(cart=cart, product=product).qty == 2
