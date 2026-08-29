"""The two row locks in `orders/services.py`, pinned so that deleting either fails the suite.

`refund_order` and `place_order` are both read-check-write. One reads `SUM(Refund.amount)` through
`Order.refunded_total`, compares it to the cap, then INSERTs a `Refund`. The other COUNTs
`PromoRedemption` rows through `pricing.validate_promo`, then INSERTs a `PromoRedemption`. Each now
re-fetches the row its check hangs off under `select_for_update()` first, inside the transaction it
was already in.

This file exists because the obvious way to test that, two threads and an assertion about the
outcome, proves nothing at all on the database a developer runs, for two independent reasons:

* `select_for_update()` compiles to nothing on SQLite. `DatabaseFeatures.has_select_for_update` is
  False there and Django's SQL compiler guards the entire FOR UPDATE branch on that flag, so the
  call emits no locking clause and raises no error either.
* `transaction_mode=IMMEDIATE` in `northwind/settings.py` makes every atomic block take SQLite's
  single database-wide write lock at BEGIN, with `timeout` making the loser wait. The two
  transactions are therefore already fully serialised before any code in this repository runs.

A threaded test would consequently pass with the fix, without the fix, and after the fix had been
deleted, which is exactly the trap `northwind/tests/test_database_options.py` names in its own
docstring. The answer is the same one it reached: assert the mechanism, not the outcome.

Two layers here, and the genuine threaded race next door in `test_refund_race.py` as supporting
evidence rather than as the gate:

1. The lock is REQUESTED, against the right model, and BEFORE the read it protects.
   `QuerySet.select_for_update()` is called identically on every backend and only the compiler
   drops it, so this layer runs and fails everywhere, SQLite included. This is the gate.

   The ordering half was added after a review pass built two mutants that this file passed: the
   cap read moved above the lock in `refund_order`, and the promo lock moved below `validate_promo`
   in `place_order`. Both leave the race wide open. Recording only which model was locked detects
   a lock that is absent and not one that is useless, and a lock taken after its read is exactly
   as useless as no lock at all.
2. The request reaches the database as real SQL. Only meaningful where row locks exist, so it is
   skipped on the capability flag rather than on the engine string in settings.

A failure here means an over-cap refund, or a promo redeemed past `max_redemptions`, is one
concurrent request away under PostgreSQL, silently and with no exception anywhere to notice it.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django.db.models.query import QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from carts.models import Cart, CartLine
from catalog.models import Product
from orders import services
from orders.models import Order
from orders.tests.test_locking_helpers import assert_locked_before_read
from promos.models import PromoCode

pytestmark = pytest.mark.django_db

# Alice's, total 64.35 with a 10.00 staff refund already against it, so 54.35 is left. Used here
# only because it is an order a refund can legally be written on at all.
REFUNDABLE_ORDER = "NW-A1000001"

NEEDS_ROW_LOCKS = pytest.mark.skipif(
    not connection.features.has_select_for_update,
    reason=(
        "this backend has no SELECT ... FOR UPDATE, so Django's compiler drops the locking clause "
        "before it becomes SQL and there is nothing in the query text to look for. On SQLite that "
        "is doubly moot: transaction_mode=IMMEDIATE already serialises every writer at BEGIN, so "
        "the race this locks against cannot be staged there either"
    ),
)


# ── fixtures and world-building ──────────────────────────────────────────────────────────────


@pytest.fixture
def trace() -> Iterator[list[str]]:
    """An ordered log of every lock taken and every protected read, as it happens.

    ORDER IS THE POINT, and an earlier version of this fixture missed it. That version recorded
    only which model each `select_for_update()` was called on, which detects a lock that is absent
    and cannot detect one that is useless. Two mutants proved it: moving the cap read to before
    the lock in `refund_order`, and moving the promo lock down below `validate_promo` in
    `place_order`. Both leave the race wide open and both passed. A lock acquired after the read
    it protects serialises nothing at all, so "a lock was requested somewhere" is not the property
    worth asserting.

    Entries are:
      lock:<Model>     select_for_update() was called on a queryset of that model
      read:refund-cap  refund_error was asked whether an amount fits under the remaining balance
      read:redemptions validate_promo counted this code's redemptions
      read:stock       _stock_error compared the cart against what is on the shelf

    `QuerySet.select_for_update` is patched rather than either manager's, because
    `Manager.select_for_update` is a generated wrapper that resolves the method on the queryset at
    call time, so one patch catches `Order.objects...` and `PromoCode.objects...` alike. The two
    pricing functions are patched on the `services` module's own references, which is where the
    calls resolve.

    Every original is still called, so the services behave exactly as they normally would. A stub
    that swallowed the lock would make this file pass against a service that then fetched nothing.
    """
    original_lock = QuerySet.select_for_update
    original_refund_error = services.pricing.refund_error
    original_validate_promo = services.pricing.validate_promo
    original_stock_error = services._stock_error
    events: list[str] = []

    def recording_lock(self: QuerySet, *args: Any, **kwargs: Any) -> QuerySet:
        events.append(f"lock:{self.model.__name__}")
        return original_lock(self, *args, **kwargs)

    def recording_refund_error(*args: Any, **kwargs: Any) -> Any:
        events.append("read:refund-cap")
        return original_refund_error(*args, **kwargs)

    def recording_validate_promo(*args: Any, **kwargs: Any) -> Any:
        events.append("read:redemptions")
        return original_validate_promo(*args, **kwargs)

    def recording_stock_error(*args: Any, **kwargs: Any) -> Any:
        events.append("read:stock")
        return original_stock_error(*args, **kwargs)

    QuerySet.select_for_update = recording_lock  # type: ignore[method-assign]
    services.pricing.refund_error = recording_refund_error  # type: ignore[assignment]
    services.pricing.validate_promo = recording_validate_promo  # type: ignore[assignment]
    services._stock_error = recording_stock_error  # type: ignore[assignment]
    try:
        yield events
    finally:
        QuerySet.select_for_update = original_lock  # type: ignore[method-assign]
        services.pricing.refund_error = original_refund_error  # type: ignore[assignment]
        services.pricing.validate_promo = original_validate_promo  # type: ignore[assignment]
        services._stock_error = original_stock_error  # type: ignore[assignment]



def a_code_with_headroom() -> PromoCode:
    """A saved code nobody has redeemed yet.

    Built rather than taken from the seed on purpose: LAUNCH50 is deliberately exhausted there and
    Alice has already spent her one WELCOME10, so either would send `place_order` down the refusal
    path and the lock would never be reached.
    """
    now = timezone.now()
    return PromoCode.objects.create(
        code="LOCKROOM",
        kind=PromoCode.Kind.PERCENT,
        value=Decimal("10.00"),
        min_subtotal=Decimal("0.00"),
        max_redemptions=5,
        per_customer_limit=0,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=1),
        is_public=True,
        is_active=True,
        stackable=True,
    )


def a_cart_ready_to_check_out(user: Any, promo: PromoCode) -> Cart:
    """One in-stock line and a promo, on the customer's live cart.

    `one_active_cart_per_user` means there is at most one to find, and the existing lines are
    cleared first so `one_line_per_product_per_cart` cannot collide with whatever the seed left.
    """
    CartLine.objects.filter(cart__user=user).delete()
    cart, _ = Cart.objects.get_or_create(user=user, is_active=True, defaults={"session_key": ""})
    product = Product.objects.filter(is_active=True, stock__gte=1).order_by("sku").first()
    assert product is not None, "the seed must carry at least one active product in stock"
    CartLine.objects.create(cart=cart, product=product, qty=1, unit_price=product.price)
    cart.promo = promo
    cart.save(update_fields=("promo", "updated_at"))
    return cart


# ── layer 1: the lock is requested, on every backend ─────────────────────────────────────────


def test_a_refund_locks_the_order_before_reading_the_cap(trace: list[str]) -> None:
    order = Order.objects.get(number=REFUNDABLE_ORDER)
    services.refund_order(order, Decimal("5.00"), "one bag was stale")
    assert_locked_before_read(
        trace,
        "lock:Order",
        "read:refund-cap",
        "refund_order read the refunded total and then inserted a Refund, so two concurrent "
        "refunds can each pass a cap only one of them fits under.",
    )


def test_checkout_locks_the_promo_before_counting_its_redemptions(
    bob: Any, trace: list[str]
) -> None:
    cart = a_cart_ready_to_check_out(bob, a_code_with_headroom())
    services.place_order(bob, cart)
    assert_locked_before_read(
        trace,
        "lock:PromoCode",
        "read:redemptions",
        "place_order counted the redemptions and then inserted one, so two concurrent checkouts "
        "can take a code past max_redemptions.",
    )


def test_a_cancellation_locks_the_order_it_reads_the_status_from(bob: Any, trace: list[str]) -> None:
    """The third writer, and the reason the other two can promise anything.

    `refund_order`'s guarantee is a property of the discipline rather than of its own lock: it
    holds only while every service-path writer takes the same row first. `cancel_order` writes
    `Order.status`, which is the field `refund_order` re-reads under its lock, so a cancel that
    skipped the lock broke the refund's guarantee from outside it.
    """
    cart = a_cart_ready_to_check_out(bob, a_code_with_headroom())
    order = services.place_order(bob, cart)
    trace.clear()
    services.cancel_order(order)
    assert "lock:Order" in trace, (
        "cancel_order checked is_cancellable against an instance fetched outside the "
        "transaction and then wrote the status, so a refund committing in between is "
        f"silently overwritten.\n  events: {trace}"
    )


def test_checkout_locks_the_products_before_checking_their_stock(
    bob: Any, trace: list[str]
) -> None:
    """The other half of the same function, which was left open when the promo half was closed.

    Two checkouts racing the last unit both read the stock from the instance fetched with the
    cart, both pass the check, and the second F() decrement drives a PositiveIntegerField below
    zero. The database rejects that, so the customer gets a 500 instead of "only 1 left".
    """
    cart = a_cart_ready_to_check_out(bob, a_code_with_headroom())
    services.place_order(bob, cart)
    assert_locked_before_read(
        trace,
        "lock:Product",
        "read:stock",
        "place_order checked the stock against a snapshot taken before the transaction and then "
        "decremented, so two checkouts can each pass a check only one of them fits under.",
    )


def test_a_checkout_without_a_promo_locks_nothing(bob: Any, trace: list[str]) -> None:
    """The lock is conditional on there being a code, and it must stay that way.

    Locking unconditionally would mean an ordinary checkout waiting on a row it has no interest
    in, and there is no cap to protect when the cart carries no promo.
    """
    cart = a_cart_ready_to_check_out(bob, a_code_with_headroom())
    cart.promo = None
    cart.save(update_fields=("promo", "updated_at"))
    services.place_order(bob, cart)
    assert "lock:PromoCode" not in trace
    # The product lock is NOT conditional and must stay unconditional: every checkout decrements
    # stock, so every checkout has something to serialise.
    assert "lock:Product" in trace


# ── layer 2: the request becomes SQL where row locks exist ───────────────────────────────────


@NEEDS_ROW_LOCKS
def test_the_refund_lock_reaches_the_database_as_for_update() -> None:
    order = Order.objects.get(number=REFUNDABLE_ORDER)
    with CaptureQueriesContext(connection) as queries:
        services.refund_order(order, Decimal("5.00"), "captured")
    assert any("FOR UPDATE" in query["sql"].upper() for query in queries), (
        "no statement in refund_order carried a locking clause"
    )


@NEEDS_ROW_LOCKS
def test_the_promo_lock_reaches_the_database_as_for_update(bob: Any) -> None:
    cart = a_cart_ready_to_check_out(bob, a_code_with_headroom())
    with CaptureQueriesContext(connection) as queries:
        services.place_order(bob, cart)
    assert any("FOR UPDATE" in query["sql"].upper() for query in queries), (
        "no statement in place_order carried a locking clause"
    )
