"""Cart resolution and the anonymous-to-signed-in merge.

There are two resolvers and the difference is whether the caller is about to write.
`active_cart()` opens a cart row if there is none; `visible_cart()` never does. A Cart row is a
record that somebody started shopping, so reading the cart page must not write one.

One function decides which cart a request is talking about, because the REST views and the agent's
`view_cart` / `add_to_cart` tools must land on the same row. Spec §4 tools 3 and 4 are only
measurable if the agent and the customer share a cart. The `one_active_cart_per_user` constraint
makes that a database guarantee rather than a convention.

Nothing here is weakened for the benchmark: a cart is reachable only from its owner's session.
"""

from __future__ import annotations

from django.db import transaction
from django.db.models import QuerySet
from rest_framework.request import Request

from accounts.models import User
from carts.models import Cart, CartLine
from orders import pricing


def lines_of(cart: Cart) -> QuerySet[CartLine]:
    """Cart lines with the product prefetched, because the serialiser reads product fields on each.

    Safe on the unsaved `empty_cart()` stand-in: its id is 0, which matches no `CartLine`.
    """
    return cart.lines.select_related("product", "product__category")


def totals_for(cart: Cart) -> pricing.Totals:
    """Spec §3's money paragraph, applied to a cart. The arithmetic itself lives in pricing."""
    return pricing.compute_totals(list(lines_of(cart)), cart.promo)


# ── looking, without creating ─────────────────────────────────────────────────────────────────


def existing_cart_for_user(user: User) -> Cart | None:
    return Cart.objects.filter(user=user, is_active=True).first()


def existing_cart_for_session(session_key: str) -> Cart | None:
    if not session_key:
        # No session key means the browser has never been given one, so it can own no cart.
        return None
    return Cart.objects.filter(session_key=session_key, user__isnull=True, is_active=True).first()


def empty_cart() -> Cart:
    """An unsaved, empty stand-in for "this visitor has no cart yet".

    Serialised exactly like a real cart, with the same fields and the same totals out of `orders/pricing.py`,
    so the read path stays one code path and cannot drift from the write path. Its id is 0
    because the response contract (and the generated `Cart` TypeScript type) declares a number
    and there is no row to name; no endpoint takes a cart id, so the value is never a handle.

    It is never saved: only the mutating endpoints persist a cart, through `active_cart()`.
    """
    return Cart(id=0, is_active=True)


def visible_cart(request: Request) -> Cart:
    """The cart to SHOW this request, without bringing one into existence.

    WAS: the read path called `active_cart()`, so every `GET /cart` inserted a Cart row, and for
    an anonymous visitor forced `session.save()`, so a session row with it. One crawler, one
    preflight, one health check or one prefetch per visitor was a permanent empty cart, and the
    table stopped meaning "somebody started shopping". That matters beyond tidiness here: `Cart`
    rows are fixture state the benchmark resets between scenarios, and rows created by merely
    LOOKING are noise in it.

    A visitor with no cart is served the empty stand-in, which prices to 0.00 throughout.
    """
    if request.user.is_authenticated:
        cart = existing_cart_for_user(request.user)
    else:
        cart = existing_cart_for_session(request.session.session_key or "")
    return cart if cart is not None else empty_cart()


# ── resolving a cart to WRITE to ──────────────────────────────────────────────────────────────


def cart_for_user(user: User) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user, is_active=True, defaults={"session_key": ""})
    return cart


def cart_for_session(session_key: str) -> Cart:
    cart = existing_cart_for_session(session_key)
    return cart or Cart.objects.create(session_key=session_key, is_active=True)


def active_cart(request: Request) -> Cart:
    """The live cart for a request that is about to CHANGE it, created if it does not exist.

    Every caller writes: adding a line, changing a quantity, applying a promo, checking out. A
    read-only caller wants `visible_cart()` instead.
    """
    if request.user.is_authenticated:
        return cart_for_user(request.user)
    if not request.session.session_key:
        # An anonymous cart needs a durable key to hang off, and Django only issues one once the
        # session is saved. Without this the browser gets a new empty cart on every request.
        request.session.save()
    return cart_for_session(request.session.session_key or "")


@transaction.atomic
def merge_session_cart(session_key: str, user: User) -> Cart | None:
    """Fold the browser's anonymous cart into the customer's on login, then retire it.

    Quantities add rather than overwrite: a customer who added two bags before signing in and one
    after expects three, and `one_line_per_product_per_cart` forbids keeping them as two rows.

    Returns the customer's cart, or None when they have none and there was nothing to fold in.

    WAS: `cart_for_user()` ran first, unconditionally, so every register and every login inserted
    an empty Cart row for a customer who had added nothing. That is the same rule `visible_cart()`
    is written to keep: a Cart row records that somebody started shopping, and signing in is not
    shopping. It was visible from the API too, because `GET /cart` then answered with a persisted
    id instead of the id-0 stand-in, and it put a row per login into the fixture state the
    benchmark resets between scenarios.
    """
    source = existing_cart_for_session(session_key)
    if source is None:
        # Nothing in the browser's hands, so there is nothing to merge and no reason to open a
        # cart. The customer's existing one, if they have one, is returned untouched.
        return existing_cart_for_user(user)
    target = cart_for_user(user)
    if source.pk == target.pk:
        return target

    for line in source.lines.select_related("product"):
        existing = target.lines.filter(product=line.product).first()
        if existing is None:
            CartLine.objects.create(
                cart=target, product=line.product, qty=line.qty, unit_price=line.unit_price
            )
        else:
            existing.qty += line.qty
            existing.save(update_fields=("qty", "updated_at"))

    if target.promo is None and source.promo is not None:
        target.promo = source.promo
        target.save(update_fields=("promo", "updated_at"))

    source.lines.all().delete()
    source.is_active = False
    source.save(update_fields=("is_active", "updated_at"))
    return target
