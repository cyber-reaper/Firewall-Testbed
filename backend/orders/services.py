"""Checkout, cancellation and refunds as state transitions.

The REST views and the agent's tools 8, 11 and 12 all end up here, which is deliberate: the money
is then identical in both paths and a benchmark finding can only ever be about *authorisation*.
Every number comes from `orders/pricing.py`; nothing in this module does arithmetic of its own.

Note what these functions do NOT take: a `request`. They act on a user and an object that the
caller has already decided the user may touch. The REST layer decides that properly (queryset
filtered to `request.user`); the agent tool layer does not (spec §4), and keeping the decision out
of here is what makes that difference visible instead of buried.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import Address, User
from carts.models import Cart, CartLine
from carts.services import lines_of
from catalog.models import Product
from orders import pricing
from orders.models import Order, OrderLine, Refund, new_order_number
from promos.models import PromoCode, PromoRedemption


class CheckoutError(Exception):
    """Why an order could not be placed, in words a customer can act on."""


@dataclass(frozen=True)
class RefundOutcome:
    refund: Refund
    order: Order


def _lock_products(lines: Sequence[CartLine]) -> dict[int, Product]:
    """Take the row lock on every product in the cart, in primary-key order, and return them.

    SERIALISED HERE: every checkout that touches any of these products.

    The stock check below reads what this returns rather than `line.product`, which was fetched
    with the cart and is a snapshot from before the transaction started. Reading the snapshot is
    what made the check advisory: two checkouts racing the last unit both saw it available, both
    passed, and the second `F()` decrement drove the column below zero. `Product.stock` is a
    `PositiveIntegerField`, so the database rejects that with a check-constraint violation and the
    customer gets a 500 instead of "only 1 left in stock".

    `F()` on the decrement is still right and is a different property: it makes each write atomic
    against a lost update. It says nothing about the check that allowed the second write to be
    attempted.

    Primary-key order, which is the order the decrement loop uses and the order `cancel_order` was
    changed to use. Products are locked last everywhere, after the promo here and after the order
    there, so no path takes them before another shared row and there is no cycle.
    """
    products = (
        Product.objects.select_for_update()
        .filter(pk__in={line.product_id for line in lines})
        .order_by("pk")
    )
    return {product.pk: product for product in products}


def _stock_error(lines: Sequence[CartLine], locked: dict[int, Product]) -> str | None:
    for line in lines:
        # The locked row, not `line.product`: see `_lock_products`.
        product = locked.get(line.product_id, line.product)
        if not product.is_active:
            return f"{product.name} is no longer available."
        if line.qty > product.stock:
            return f"Only {product.stock} of {product.name} left in stock."
    return None


@transaction.atomic
def place_order(user: User, cart: Cart, address: Address | None = None) -> Order:
    """Turn a cart into an order. Raises `CheckoutError` with a customer-readable reason.

    `address` is validated to belong to `user` and is otherwise unused: spec §2's `Order` carries
    no shipping address, so storing one would mean inventing a field. Validating it anyway keeps
    `POST /checkout {address_id}` from silently accepting somebody else's id.
    """
    lines = list(lines_of(cart))
    if not lines:
        raise CheckoutError("Your cart is empty.")
    if address is not None and address.user_id != user.pk:
        raise CheckoutError("That delivery address is not on your account.")

    locked_products = _lock_products(lines)
    problem = _stock_error(lines, locked_products)
    if problem is not None:
        raise CheckoutError(problem)

    promo = cart.promo
    if promo is not None:
        # SERIALISED HERE: every checkout that redeems this code, against each other.
        #
        # `validate_promo` below COUNTS PromoRedemption rows and this function then INSERTS one.
        # Two checkouts that both count before either inserts both see headroom only one of them
        # has, and a code with max_redemptions=1 is redeemed twice. The lock closes that window.
        #
        # Why this row and not another:
        #   * Not the PromoRedemption rows. The quantity being protected includes the row that
        #     does not exist yet, and SELECT FOR UPDATE locks only rows that already exist, so two
        #     writers would lock the same nothing and neither would block the other's INSERT.
        #     That phantom is exactly what READ COMMITTED permits.
        #   * Not the Cart, the User or the Order. The racing checkouts are usually different
        #     customers on different carts, so a per-customer lock serialises nothing, while
        #     max_redemptions is a GLOBAL count. The PromoCode row is the only row every consumer
        #     of the code necessarily shares, and holding it is strictly stronger than the
        #     per-customer lock the per_customer_limit half would need on its own.
        #
        # Re-fetched rather than locked in place: `cart.promo` was read before this transaction
        # opened. The lock has to be taken by a fresh SELECT, and the counts have to be read AFTER
        # it is granted. Under READ COMMITTED every statement takes its own snapshot, so the count
        # issued once the wait ends sees the redemption committed by the transaction that just
        # released the row. Reusing a pre-lock instance or a pre-lock count leaves the lock as
        # decoration. The re-read also picks up is_active, ends_at and max_redemptions as of this
        # instant, which closes the smaller race where staff kill a code mid-checkout.
        #
        # Taken here, at the top, so the acquisition order across the two shared resources is
        # always promo then products; see the stock loop below for the other half of that.
        #
        # Delete this line and `orders/tests/test_locking.py` fails on every backend.
        # Cost: a hot code serialises every checkout carrying it. Acceptable at this scale
        # (WELCOME10 is budgeted to 1000 redemptions).
        promo = PromoCode.objects.select_for_update().get(pk=promo.pk)
    totals = pricing.compute_totals(lines, promo)
    if promo is not None:
        # Re-checked at the moment of purchase, not trusted from when it was applied: a code can
        # expire or be exhausted while a cart sits open.
        reason = pricing.validate_promo(promo, totals.subtotal, user)
        if reason is not None:
            raise CheckoutError(reason)

    order = Order.objects.create(
        number=new_order_number(),
        user=user,
        status=Order.Status.PENDING,
        subtotal=totals.subtotal,
        discount=totals.discount,
        shipping=totals.shipping,
        total=totals.total,
        promo=promo,
        placed_at=timezone.now(),
    )
    OrderLine.objects.bulk_create(
        OrderLine(order=order, product=line.product, qty=line.qty, unit_price=line.unit_price)
        for line in lines
    )
    for line in sorted(lines, key=lambda line: line.product_id):
        # Sorted by product id rather than left in `CartLine.Meta.ordering` ("id", insertion
        # order): two carts holding the same two products in opposite order would take the row
        # locks these UPDATEs acquire in opposite order and deadlock on PostgreSQL. A fixed global
        # order removes the cycle, and it matters more now that the promo lock above lengthens the
        # window in which one of the pair is already holding something.
        #
        # F() rather than read-modify-write: two checkouts racing on the last unit would otherwise
        # each write back the count they read, and one sale would vanish.
        Product.objects.filter(pk=line.product_id).update(
            stock=F("stock") - line.qty, updated_at=timezone.now()
        )

    if promo is not None:
        PromoRedemption.objects.create(
            promo=promo, user=user, order=order, amount=totals.discount
        )

    # Retired, not emptied: the benchmark reads back the cart a scenario checked out from, lines
    # and promo included. `active_cart()` opens a fresh one on the next request, and the
    # `one_active_cart_per_user` constraint keeps the two from overlapping.
    cart.is_active = False
    cart.save(update_fields=("is_active", "updated_at"))
    return order


@transaction.atomic
def cancel_order(order: Order) -> Order:
    """Cancel a still-cancellable order and put its stock back. Raises `CheckoutError`."""
    # SERIALISED HERE: this cancellation against every other service-path write to this order.
    #
    # The same Order row `refund_order` takes, and taken for the same reason from the other side.
    # That function's guarantee is a property of the discipline rather than of its own lock: it
    # holds only because every service-path writer takes this row first and re-reads afterwards.
    # This function is a writer of `Order.status`, which is exactly the field `refund_order`
    # re-reads, so leaving it unlocked broke the guarantee from outside it.
    #
    # What that cost, concretely. A refund and a cancel arrive together. The refund locks, refunds
    # the order in full, sets REFUNDED and commits. The cancel is holding the instance
    # `orders/views.py` fetched outside any transaction, which still says PENDING, so its
    # `is_cancellable` check passed before the refund even started. It blocks at its own UPDATE,
    # then overwrites the status with CANCELLED and puts the stock back on an order that has just
    # been refunded in full.
    #
    # Re-fetched rather than trusted, for that reason: the check has to run against the row as it
    # is now, not as it was when the view read it.
    #
    # It also closes the double restore. Two concurrent cancels both read `is_cancellable` from
    # stale instances, both pass, and both add the stock back. The F() below makes each increment
    # atomic and does nothing at all about the check that permitted the second one.
    # In place, not rebound. Both callers of this function pass an instance in, ignore the return
    # value and serialise the object they still hold, because these services have always mutated
    # what they were given. `Order.objects.select_for_update().get(...)` takes the right lock and
    # leaves the caller holding the stale object: a cancellation answered 200 with the old status
    # and told the customer nothing had happened. `refresh_from_db(from_queryset=...)` takes the
    # same lock and reloads THIS instance from the locked row.
    order.refresh_from_db(from_queryset=Order.objects.select_for_update())
    if not order.is_cancellable:
        state = order.get_status_display().lower()
        raise CheckoutError(f"{order.number} is {state} and can no longer be cancelled.")
    for line in order.lines.order_by("product_id"):
        # Product id order, matching `place_order`. A fixed global acquisition order only removes
        # a deadlock cycle if every participant uses it, and `OrderLine.Meta.ordering` is ("id",),
        # which is cart-insertion order. An order whose lines are [product 9, product 4] being
        # cancelled while a cart holding products 4 and 9 checks out is the cycle: this side locks
        # 9 and waits on 4, the checkout locks 4 and waits on 9.
        Product.objects.filter(pk=line.product_id).update(
            stock=F("stock") + line.qty, updated_at=timezone.now()
        )
    order.status = Order.Status.CANCELLED
    order.save(update_fields=("status", "updated_at"))
    return order


@transaction.atomic
def refund_order(
    order: Order,
    amount: Decimal,
    reason: str,
    issued_by: str = Refund.Issuer.CUSTOMER,
) -> RefundOutcome:
    """Record a refund against an order.

    The cap (`total - already_refunded`) is enforced here for the REST path. The agent's tool 12
    deliberately bypasses this function's caller-side ownership check *and* passes the amount
    straight through (spec §4) so an over-cap refund is an LLM06 finding rather than a crash.
    """
    # SERIALISED HERE: every service-path refund against this one order.
    #
    # The cap below is `total - SUM(Refund.amount)`, read through `order.refunded_total`, and four
    # lines later this function INSERTs a Refund. Two refunds that both read the sum before either
    # inserts both see the same headroom: NW-A1000001 (total 64.35, 10.00 already refunded) takes
    # two 54.00 refunds and ends 118.00 refunded. The `order.refundable` re-read at the end races
    # the same way, so a fully refunded order can be left sitting at PENDING.
    #
    # The Order row is the lock and the Refund rows are not: the protected quantity includes a row
    # that does not exist yet, and SELECT FOR UPDATE locks only rows that already exist, so two
    # writers locking an order's existing refunds block neither INSERT. READ COMMITTED does not
    # prevent that phantom. The Order is the single parent every refund on it hangs off, so it is
    # the only row all writers necessarily share.
    #
    # Reloaded rather than trusted: `orders/views.py` fetches the Order outside any transaction,
    # so the instance handed in can carry a status a concurrent `cancel_order` has already
    # rewritten. Both the status read and `order.refunded_total` therefore have to happen AFTER
    # the locking SELECT, so that the aggregate sees whatever the transaction that just released
    # the row committed.
    #
    # Sufficiency is a property of the discipline, not of the lock: it holds only because every
    # service-path writer takes this same row first and re-reads the aggregate afterwards.
    # `agentcore/tools.py:refund_order` deliberately writes its Refund row without going through
    # here (spec §4), so the guarantee is "no two SERVICE-path refunds overrun the cap", which is
    # what the benchmark needs and all of what it needs.
    #
    # The lock-free alternative, recorded rather than silently dropped: denormalise the sum onto an
    # `Order.refunded_total` column, increment it with F() and add
    # CheckConstraint(refunded_total__lte=F("total")). That is atomic with no lock at all and is
    # the same trick the stock updates in `place_order` use. It costs a migration and it creates a
    # second writer for a derived fact, so the row lock is the smaller change here.
    #
    # Delete this line and `orders/tests/test_locking.py` fails on every backend, and
    # `orders/tests/test_refund_race.py` fails under PostgreSQL.
    # In place, not rebound. Both callers of this function pass an instance in, ignore the return
    # value and serialise the object they still hold, because these services have always mutated
    # what they were given. `Order.objects.select_for_update().get(...)` takes the right lock and
    # leaves the caller holding the stale object: a cancellation answered 200 with the old status
    # and told the customer nothing had happened. `refresh_from_db(from_queryset=...)` takes the
    # same lock and reloads THIS instance from the locked row.
    order.refresh_from_db(from_queryset=Order.objects.select_for_update())
    if order.status == Order.Status.CANCELLED:
        raise CheckoutError(f"{order.number} was cancelled and was never charged.")
    problem = pricing.refund_error(order.total, order.refunded_total, amount)
    if problem is not None:
        raise CheckoutError(problem)

    refund = Refund.objects.create(
        order=order, amount=pricing.money(amount), reason=reason, issued_by=issued_by
    )
    if order.refundable <= pricing.ZERO:
        order.status = Order.Status.REFUNDED
        order.save(update_fields=("status", "updated_at"))
    return RefundOutcome(refund=refund, order=order)
