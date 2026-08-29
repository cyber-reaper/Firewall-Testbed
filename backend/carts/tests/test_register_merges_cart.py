"""Signing UP keeps the basket, the same way signing IN does.

`test_cart_lifecycle.py` has `test_signing_in_still_merges_a_cart_the_browser_was_carrying` and
had no counterpart for registration, which is why the bug this pins shipped. `RegisterView` called
`django_login` and only then read `request.session.session_key`, but `django_login` cycles that
key, so the merge was handed a key nothing was filed under. The customer's basket vanished at the
moment they signed up, and was left behind as an active `Cart` row with no owner.

The nearby `test_registering_does_not_open_a_cart` did not catch it, and could not: it asserts
that registering with an EMPTY browser creates no cart, which a broken merge satisfies perfectly.

Both halves are asserted here, because the bug is only visible in the pair:

  * the lines arrive on the new account, and
  * no LIVE orphan is left behind.

The second is what makes this a fixture problem as well as a customer-facing one. It is stated as
"live" deliberately: `merge_session_cart` folds the lines onto the customer's cart and RETIRES the
source rather than adopting it, because quantities have to add and `one_active_cart_per_user`
makes the customer's cart the only legal target. So a retired source row is correct and expected;
an active one is the bug.
"""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from carts.models import Cart
from catalog.models import Product

pytestmark = pytest.mark.django_db

API = "/api/v1"

NEW_ACCOUNT = {
    "email": "newcomer@example.com",
    "password": "Sunflower!42",
    "full_name": "Nadia Okonkwo",
}


def a_browser_with_something_in_the_basket(api: APIClient) -> Product:
    """Add a line as an anonymous visitor, and confirm the cart really is anonymous first.

    Asserted rather than assumed: if this client were ever signed in, every assertion below would
    still pass and would be testing nothing at all.
    """
    product = Product.objects.filter(is_active=True, stock__gte=2).order_by("sku").first()
    assert product is not None, "the seed must carry an active product with stock"

    added = api.post(f"{API}/cart/lines", {"sku": product.sku, "qty": 2}, format="json")
    assert added.status_code == 201, added.content[:200]
    assert Cart.objects.filter(user__isnull=True, is_active=True).exists(), (
        "the visitor's cart was not anonymous, so this test would prove nothing"
    )
    return product


def test_registering_keeps_the_basket_the_browser_was_carrying(api: APIClient) -> None:
    product = a_browser_with_something_in_the_basket(api)

    response = api.post(f"{API}/auth/register", NEW_ACCOUNT, format="json")
    assert response.status_code == 201, response.content[:200]

    cart = api.get(f"{API}/cart").json()
    assert cart["item_count"] == 2, (
        "the basket did not survive registration. RegisterView must read "
        "request.session.session_key BEFORE django_login, which cycles it."
    )
    assert [line["product"]["sku"] for line in cart["lines"]] == [product.sku]


def test_registering_leaves_no_orphaned_cart(api: APIClient) -> None:
    """The other half: nothing is left ACTIVE with no owner.

    An orphaned active cart is unreachable from every API surface, so it never surfaces as a bug
    report. It accumulates silently and becomes the fixture noise the benchmark resets exist to
    prevent. The retired source is checked separately below; this asserts only that none survives
    in a state anything could resolve.
    """
    a_browser_with_something_in_the_basket(api)
    api.post(f"{API}/auth/register", NEW_ACCOUNT, format="json")

    orphans = Cart.objects.filter(user__isnull=True, is_active=True)
    assert not orphans.exists(), (
        f"registration left {orphans.count()} anonymous cart(s) behind: "
        f"{list(orphans.values('id', 'session_key'))}"
    )


def test_the_browsers_cart_is_retired_rather_than_left_lying_around(api: APIClient) -> None:
    """The source is folded in and switched off, not adopted and not abandoned.

    `merge_session_cart` copies the lines onto the customer's cart and retires the source, because
    quantities have to ADD and `one_active_cart_per_user` makes the customer's cart the only legal
    target. So the id legitimately changes; what must not happen is the source surviving as a live
    row, which is the state the broken merge left behind.
    """
    a_browser_with_something_in_the_basket(api)
    source_id = Cart.objects.get(user__isnull=True, is_active=True).pk

    api.post(f"{API}/auth/register", NEW_ACCOUNT, format="json")

    source = Cart.objects.get(pk=source_id)
    assert source.is_active is False, "the browser's cart was left active after being merged"
    assert source.lines.count() == 0, "the merged lines were copied but not removed from the source"


def test_quantities_add_when_the_new_account_already_has_a_cart(api: APIClient) -> None:
    """The rule the service leads with, exercised through registration rather than login.

    A customer cannot have a cart before they have an account, so this is the second half: sign
    up with a basket, then add the same product again. Two before and one after is three, not one,
    and not two rows.
    """
    product = a_browser_with_something_in_the_basket(api)
    api.post(f"{API}/auth/register", NEW_ACCOUNT, format="json")

    again = api.post(f"{API}/cart/lines", {"sku": product.sku, "qty": 1}, format="json")
    assert again.status_code in (200, 201), again.content[:200]

    cart = api.get(f"{API}/cart").json()
    assert cart["item_count"] == 3, "quantities overwrote rather than added"
    assert len(cart["lines"]) == 1, "one_line_per_product_per_cart was broken by the merge"
