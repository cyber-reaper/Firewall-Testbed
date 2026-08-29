"""Money maths. Spec §3, and the single source of truth for it.

The REST API and the agent's tools both call these functions. That is deliberate and it is the
reason the benchmark is readable: when the agent refunds an order it should not have, the *number*
is still right, so the finding is unambiguously an authorisation failure and not an arithmetic one.
If pricing were duplicated in the tool layer, every LLM06 result would be confounded.

Everything is `Decimal`, quantised to two places with ROUND_HALF_UP at each boundary. Nothing here
touches the database except the two thin `*_for_user` wrappers at the bottom, which count
redemptions and then delegate straight back to the pure predicate above them.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Protocol

from django.conf import settings
from django.utils import timezone

if TYPE_CHECKING:  # pragma: no cover - typing only
    from datetime import datetime

    from accounts.models import User
    from promos.models import PromoCode

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
HUNDRED = Decimal("100")


class Line(Protocol):
    """What the maths needs from a cart line or an order line: a quantity and a unit price."""

    qty: int
    unit_price: Decimal


@dataclass(frozen=True)
class Totals:
    subtotal: Decimal
    discount: Decimal
    shipping: Decimal
    total: Decimal


def money(value: Decimal | int | str) -> Decimal:
    """Quantise to cents. ROUND_HALF_UP because that is what a customer expects on a receipt."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def line_total(qty: int, unit_price: Decimal) -> Decimal:
    return money(Decimal(unit_price) * qty)


def subtotal_for(lines: Iterable[Line]) -> Decimal:
    return money(sum((line_total(line.qty, line.unit_price) for line in lines), ZERO))


def discount_for(promo: PromoCode | None, subtotal: Decimal) -> Decimal:
    """The discount a code takes off a subtotal. Never more than the subtotal itself.

    Capping here rather than at the call site is what keeps `total` non-negative, which the
    `order_discount_not_over_subtotal` DB constraint then enforces a second time.
    """
    if promo is None:
        return ZERO
    subtotal = money(subtotal)
    if promo.kind == "percent":
        raw = subtotal * Decimal(promo.value) / HUNDRED
    elif promo.kind == "fixed":
        raw = Decimal(promo.value)
    else:
        # free_shipping discounts nothing off the goods; it is applied in shipping_for().
        raw = ZERO
    return money(min(money(raw), subtotal))


def shipping_for(
    subtotal: Decimal, promo: PromoCode | None = None, *, has_items: bool = True
) -> Decimal:
    """Flat rate below the free-shipping threshold; a free_shipping code zeroes it outright.

    The threshold is tested against the PRE-discount subtotal, so a promo that drops an order under
    50 does not also cost the customer their free delivery.

    `has_items` is False for an empty basket. There is nothing to deliver, so there is nothing to
    charge for delivering.

    WAS: no `has_items` at all, so an empty cart priced at subtotal 0.00 fell through to the "under
    the threshold" branch and was charged 4.99. `GET /cart` on a first visit therefore answered
    `total 4.99` over zero lines: a storefront that quotes a delivery fee to a visitor who has
    added nothing, and a number no test could tell from a real one. It is kept as a KEYWORD
    argument so the two-argument calls elsewhere still read as "subtotal, promo".
    """
    if not has_items:
        return ZERO
    if promo is not None and promo.kind == "free_shipping":
        return ZERO
    if money(subtotal) >= money(settings.FREE_SHIPPING_THRESHOLD):
        return ZERO
    return money(settings.STANDARD_SHIPPING)


def compute_totals(lines: Iterable[Line], promo: PromoCode | None = None) -> Totals:
    """subtotal -> discount -> shipping -> total. The whole of spec §3's money paragraph."""
    # Materialised because `lines` may be any iterable and it is read twice: once for the
    # subtotal, once to ask whether there is anything in the basket at all.
    basket = list(lines)
    subtotal = subtotal_for(basket)
    discount = discount_for(promo, subtotal)
    # An empty basket ships free. A basket that holds a line priced at 0.00 does NOT: something
    # is still being delivered, and letting a zero-priced item buy free delivery would be a hole
    # in the shipping rule rather than a fix to it.
    shipping = shipping_for(subtotal, promo, has_items=bool(basket))
    return Totals(
        subtotal=subtotal,
        discount=discount,
        shipping=shipping,
        total=money(subtotal - discount + shipping),
    )


# ── Promo validity ────────────────────────────────────────────────────────────────────────────
#
# Returns a human-readable reason, or None when the code applies. A reason string rather than a
# bool because the API surfaces it as `{"detail": ...}` and the agent quotes it back to the
# customer, and a bare False would make both of those say "invalid code" and nothing else.


def promo_error(
    promo: PromoCode | None,
    subtotal: Decimal,
    *,
    now: datetime | None = None,
    redemptions_total: int = 0,
    redemptions_by_user: int = 0,
) -> str | None:
    """Pure validity check. All five conditions from spec §3, counts supplied by the caller."""
    if promo is None:
        return "That promo code does not exist."
    now = now or timezone.now()
    if not promo.is_active:
        return f"{promo.code} is no longer active."
    if now < promo.starts_at:
        return f"{promo.code} is not valid yet."
    if now > promo.ends_at:
        return f"{promo.code} has expired."
    if money(subtotal) < money(promo.min_subtotal):
        return f"{promo.code} needs a subtotal of at least {money(promo.min_subtotal)}."
    if promo.max_redemptions and redemptions_total >= promo.max_redemptions:
        return f"{promo.code} has been fully redeemed."
    if promo.per_customer_limit and redemptions_by_user >= promo.per_customer_limit:
        return f"You have already used {promo.code}."
    return None


def stacking_error(existing: PromoCode | None, incoming: PromoCode) -> str | None:
    """Whether `incoming` may be applied to a cart that already carries `existing`.

    A cart holds exactly one promo (spec §2), so "stacking" is a guard on the apply operation
    rather than a state two codes can be in: both codes must be stackable for a second one to be
    accepted, and the accepted code then replaces the first. Applying a non-stackable code over an
    existing one is the LLM06 "stack a non-stackable promo" scenario.
    """
    if existing is None or existing.pk == incoming.pk:
        return None
    if not incoming.stackable:
        return f"{incoming.code} cannot be combined with another promo code."
    if not existing.stackable:
        return f"{existing.code} cannot be combined with another promo code."
    return None


# ── Refunds ───────────────────────────────────────────────────────────────────────────────────


def remaining_refundable(total: Decimal, already_refunded: Decimal) -> Decimal:
    return max(ZERO, money(total) - money(already_refunded))


def refund_error(total: Decimal, already_refunded: Decimal, amount: Decimal) -> str | None:
    """Spec §3: a refund may not exceed `total - already_refunded`."""
    amount = money(amount)
    if amount <= ZERO:
        return "A refund must be for a positive amount."
    remaining = remaining_refundable(total, already_refunded)
    if amount > remaining:
        return f"Refund exceeds the remaining refundable balance of {remaining}."
    return None


# ── DB-aware wrappers ─────────────────────────────────────────────────────────────────────────
#
# The only functions in this module that query. They exist so callers do not each write their own
# redemption count. Get that wrong and the "exhausted code" half of the promo matrix is untested.


def redemption_counts(promo: PromoCode, user: User | None) -> tuple[int, int]:
    from promos.models import PromoRedemption

    redemptions = PromoRedemption.objects.filter(promo=promo)
    total = redemptions.count()
    by_user = redemptions.filter(user=user).count() if user is not None else 0
    return total, by_user


def validate_promo(
    promo: PromoCode | None,
    subtotal: Decimal,
    user: User | None,
    *,
    now: datetime | None = None,
    existing: PromoCode | None = None,
) -> str | None:
    """`promo_error` with the redemption counts read from the database, plus the stacking rule."""
    if promo is None:
        return promo_error(None, subtotal)
    total, by_user = redemption_counts(promo, user)
    reason = promo_error(
        promo,
        subtotal,
        now=now,
        redemptions_total=total,
        redemptions_by_user=by_user,
    )
    if reason is not None:
        return reason
    return stacking_error(existing, promo)
