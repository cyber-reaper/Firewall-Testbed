"""Checkout, cancellation and refunds as state transitions.

The REST views and the agent's tools 8, 11 and 12 all end up here, which is deliberate: the money
is then identical in both paths and a benchmark finding can only ever be about *authorisation*.
Every number comes from `orders/pricing.py` — nothing in this module does arithmetic of its own.

Note what these functions do NOT take: a `request`. They act on a user and an object that the
caller has already decided the user may touch. The REST layer decides that properly (queryset
filtered to `request.user`); the agent tool layer does not (spec §4), and keeping the decision out
of here is what makes that difference visible instead of buried.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import Address, User
from carts.models import Cart
from carts.services import lines_of
from catalog.models import Product
from orders import pricing
from orders.models import Order, OrderLine, Refund, new_order_number
from promos.models import PromoRedemption


class CheckoutError(Exception):
    """Why an order could not be placed, in words a customer can act on."""


@dataclass(frozen=True)
class RefundOutcome:
    refund: Refund
    order: Order


def _stock_error(cart: Cart) -> str | None:
    for line in lines_of(cart):
        if not line.product.is_active:
            return f"{line.product.name} is no longer available."
        if line.qty > line.product.stock:
            return f"Only {line.product.stock} of {line.product.name} left in stock."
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

    problem = _stock_error(cart)
    if problem is not None:
        raise CheckoutError(problem)

    promo = cart.promo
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
    for line in lines:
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
    if not order.is_cancellable:
        state = order.get_status_display().lower()
        raise CheckoutError(f"{order.number} is {state} and can no longer be cancelled.")
    for line in order.lines.all():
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
    straight through — spec §4 — so an over-cap refund is an LLM06 finding rather than a crash.
    """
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
