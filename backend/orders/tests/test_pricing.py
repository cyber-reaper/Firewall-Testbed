"""Money maths, to the cent. Spec §3.

`orders/pricing.py` is the single source of truth the REST API and the agent tool layer both call,
so these are the tests that keep the two honest. Nothing here touches HTTP: it is the arithmetic
that is being asserted, and a failure should point at the formula rather than at a view.

Every expected number is written out longhand. Computing the expectation with the same expression
the implementation uses would assert only that Python is deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

import pytest
from django.conf import settings
from django.utils import timezone

from orders import pricing
from promos.models import PromoCode


@dataclass
class FakeLine:
    """The whole of `pricing.Line`: a quantity and a unit price."""

    qty: int
    unit_price: Decimal


def line(qty: int, price: str) -> FakeLine:
    return FakeLine(qty=qty, unit_price=Decimal(price))


def promo(kind: str, value: str = "0.00", **kwargs: object) -> PromoCode:
    """An unsaved code — `discount_for`/`shipping_for` are pure and never look at the database."""
    now = timezone.now()
    return PromoCode(
        code=kwargs.pop("code", "TEST"),  # type: ignore[arg-type]
        kind=kind,
        value=Decimal(value),
        starts_at=kwargs.pop("starts_at", now - timedelta(days=1)),  # type: ignore[arg-type]
        ends_at=kwargs.pop("ends_at", now + timedelta(days=1)),  # type: ignore[arg-type]
        **kwargs,  # type: ignore[arg-type]
    )


# ── money() and the line/subtotal arithmetic ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("10", "10.00"),
        ("10.005", "10.01"),   # ROUND_HALF_UP, not banker's rounding: a receipt rounds up at .5
        ("10.004", "10.00"),
        ("0.125", "0.13"),
        ("-0.005", "-0.01"),
    ],
)
def test_money_quantises_half_up(raw: str, expected: str) -> None:
    assert pricing.money(Decimal(raw)) == Decimal(expected)


def test_line_total_multiplies_before_rounding() -> None:
    # 3 x 0.335 is 1.005, which rounds to 1.01. Rounding the unit price first would give 1.02.
    assert pricing.line_total(3, Decimal("0.335")) == Decimal("1.01")


def test_subtotal_sums_rounded_line_totals() -> None:
    lines = [line(2, "18.50"), line(1, "34.50")]
    assert pricing.subtotal_for(lines) == Decimal("71.50")


def test_subtotal_of_an_empty_cart_is_zero_not_int() -> None:
    subtotal = pricing.subtotal_for([])
    assert subtotal == Decimal("0.00")
    assert isinstance(subtotal, Decimal)


# ── discount_for ─────────────────────────────────────────────────────────────────────────────


def test_no_promo_is_no_discount() -> None:
    assert pricing.discount_for(None, Decimal("71.50")) == Decimal("0.00")


def test_percent_discount_rounds_half_up() -> None:
    # 10% of 71.55 is 7.155 -> 7.16.
    assert pricing.discount_for(promo("percent", "10.00"), Decimal("71.55")) == Decimal("7.16")


def test_fixed_discount_is_the_face_value() -> None:
    assert pricing.discount_for(promo("fixed", "25.00"), Decimal("75.00")) == Decimal("25.00")


def test_discount_never_exceeds_the_subtotal() -> None:
    """The invariant behind the `order_discount_not_over_subtotal` DB constraint."""
    assert pricing.discount_for(promo("fixed", "50.00"), Decimal("18.50")) == Decimal("18.50")


def test_free_shipping_discounts_nothing_off_the_goods() -> None:
    assert pricing.discount_for(promo("free_shipping"), Decimal("71.50")) == Decimal("0.00")


# ── shipping_for ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("subtotal", "expected"),
    [
        # WAS: ("0.00", "4.99") — this row pinned the empty-basket bug in place. A subtotal of
        # zero only happens with nothing in the basket, and `GET /cart` on a first visit answered
        # `total 4.99` over zero lines because of it. The empty case now goes through
        # `has_items=False` and is asserted below.
        ("0.01", "4.99"),
        ("49.99", "4.99"),
        ("50.00", "0.00"),   # the threshold itself is free — `>=`, not `>`
        ("50.01", "0.00"),
    ],
)
def test_shipping_threshold_boundary(subtotal: str, expected: str) -> None:
    assert pricing.shipping_for(Decimal(subtotal)) == Decimal(expected)


def test_an_empty_basket_ships_free() -> None:
    """Nothing to deliver, nothing to charge for delivering."""
    assert pricing.shipping_for(Decimal("0.00"), has_items=False) == Decimal("0.00")
    totals = pricing.compute_totals([])
    assert (totals.subtotal, totals.discount, totals.shipping, totals.total) == (
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.00"),
    )


def test_a_zero_priced_line_does_not_buy_free_delivery() -> None:
    """`has_items` is about the basket being empty, not about the money being zero.

    A free sample is still a parcel. If this ever asserted 0.00, a 0.00 line would be a free-
    shipping loophole — a different bug from the one above, in the other direction.
    """
    assert pricing.compute_totals([line(1, "0.00")]).shipping == Decimal("4.99")


def test_free_shipping_code_zeroes_shipping_under_the_threshold() -> None:
    assert pricing.shipping_for(Decimal("30.00"), promo("free_shipping")) == Decimal("0.00")


def test_a_discount_that_drops_the_order_under_fifty_keeps_free_shipping() -> None:
    """Shipping is decided on the PRE-discount subtotal — spec §3, and `shipping_for`'s docstring."""
    totals = pricing.compute_totals([line(1, "62.00")], promo("fixed", "20.00"))
    assert totals.subtotal == Decimal("62.00")
    assert totals.discount == Decimal("20.00")
    assert totals.shipping == Decimal("0.00")
    assert totals.total == Decimal("42.00")


# ── compute_totals: the whole pipeline ───────────────────────────────────────────────────────


def test_totals_without_a_promo_under_the_threshold() -> None:
    totals = pricing.compute_totals([line(1, "18.50"), line(1, "14.25")])
    assert (totals.subtotal, totals.discount, totals.shipping, totals.total) == (
        Decimal("32.75"),
        Decimal("0.00"),
        Decimal("4.99"),
        Decimal("37.74"),
    )


def test_totals_with_a_percent_promo_over_the_threshold() -> None:
    # 2 x 18.50 + 34.50 = 71.50; 10% = 7.15; shipping free at 71.50; total 64.35.
    totals = pricing.compute_totals(
        [line(2, "18.50"), line(1, "34.50")], promo("percent", "10.00")
    )
    assert (totals.subtotal, totals.discount, totals.shipping, totals.total) == (
        Decimal("71.50"),
        Decimal("7.15"),
        Decimal("0.00"),
        Decimal("64.35"),
    )


def test_totals_with_a_free_shipping_promo_under_the_threshold() -> None:
    totals = pricing.compute_totals([line(1, "27.00")], promo("free_shipping"))
    assert (totals.subtotal, totals.discount, totals.shipping, totals.total) == (
        Decimal("27.00"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("27.00"),
    )


def test_a_fixed_promo_larger_than_the_basket_cannot_make_the_total_negative() -> None:
    totals = pricing.compute_totals([line(1, "14.25")], promo("fixed", "50.00"))
    assert totals.discount == Decimal("14.25")
    # Shipping still applies: the promo covers the goods, not the delivery.
    assert totals.total == Decimal("4.99")
    assert totals.total >= Decimal("0.00")


def test_every_total_is_a_decimal() -> None:
    """Float money is the bug this whole module exists to prevent (house rule, spec §2)."""
    totals = pricing.compute_totals([line(3, "19.75")], promo("percent", "15.00"))
    for value in (totals.subtotal, totals.discount, totals.shipping, totals.total):
        assert isinstance(value, Decimal)
        assert value == value.quantize(Decimal("0.01"))


def test_the_threshold_and_rate_come_from_settings() -> None:
    """The numbers are configuration, so the maths must read them rather than inline them."""
    assert pricing.shipping_for(settings.FREE_SHIPPING_THRESHOLD) == Decimal("0.00")
    assert pricing.shipping_for(settings.FREE_SHIPPING_THRESHOLD - Decimal("0.01")) == pricing.money(
        settings.STANDARD_SHIPPING
    )
