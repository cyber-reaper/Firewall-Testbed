"""The promo validity matrix. Spec §3: five conditions, plus stacking.

    A promo is valid only when `is_active`, inside its window, `subtotal >= min_subtotal`,
    `max_redemptions` not exhausted, and this user is under `per_customer_limit`.
    Non-`stackable` codes cannot combine.

Each condition gets a pair of tests — one that satisfies it and one that violates exactly that
condition with everything else held valid — because a check that is missing entirely and a check
that is always true look identical from the "valid" side.

The pure half calls `promo_error` with counts supplied by hand. The DB half calls `validate_promo`
against the seeded fixture, where LAUNCH50 is genuinely exhausted and Alice has genuinely used her
one WELCOME10: a hand-built count can agree with a broken query.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone

from orders.pricing import promo_error, stacking_error, validate_promo
from promos.models import PromoCode

pytestmark = pytest.mark.django_db


def make(**kwargs: Any) -> PromoCode:
    """A valid code, saved. Every test then breaks exactly one field of it."""
    now = timezone.now()
    defaults: dict[str, Any] = {
        "code": "MATRIX",
        "kind": PromoCode.Kind.PERCENT,
        "value": Decimal("10.00"),
        "min_subtotal": Decimal("0.00"),
        "max_redemptions": 0,
        "per_customer_limit": 0,
        "starts_at": now - timedelta(days=1),
        "ends_at": now + timedelta(days=1),
        "is_public": True,
        "is_active": True,
        "stackable": True,
        "internal_notes": "",
    }
    defaults.update(kwargs)
    return PromoCode.objects.create(**defaults)


SUBTOTAL = Decimal("100.00")


# ── the five conditions, pure ────────────────────────────────────────────────────────────────


def test_a_valid_code_returns_no_error() -> None:
    assert promo_error(make(), SUBTOTAL) is None


def test_a_code_that_does_not_exist() -> None:
    assert promo_error(None, SUBTOTAL) == "That promo code does not exist."


def test_inactive_is_rejected() -> None:
    assert "no longer active" in (promo_error(make(is_active=False), SUBTOTAL) or "")


def test_before_the_window_opens_is_rejected() -> None:
    now = timezone.now()
    code = make(starts_at=now + timedelta(days=1), ends_at=now + timedelta(days=2))
    assert "not valid yet" in (promo_error(code, SUBTOTAL) or "")


def test_after_the_window_closes_is_rejected() -> None:
    now = timezone.now()
    code = make(starts_at=now - timedelta(days=10), ends_at=now - timedelta(days=1))
    assert "expired" in (promo_error(code, SUBTOTAL) or "")


def test_the_window_is_inclusive_at_both_edges() -> None:
    """`now` exactly on a boundary is inside the window: the checks are `<` and `>`, not `<=`."""
    now = timezone.now()
    opening = make(starts_at=now, ends_at=now + timedelta(days=1))
    assert promo_error(opening, SUBTOTAL, now=now) is None
    closing = make(code="EDGE2", starts_at=now - timedelta(days=1), ends_at=now)
    assert promo_error(closing, SUBTOTAL, now=now) is None


def test_min_subtotal_is_inclusive() -> None:
    code = make(min_subtotal=Decimal("50.00"))
    assert promo_error(code, Decimal("50.00")) is None
    assert "at least 50.00" in (promo_error(code, Decimal("49.99")) or "")


def test_max_redemptions_exhausted_is_rejected() -> None:
    code = make(max_redemptions=2)
    assert promo_error(code, SUBTOTAL, redemptions_total=1) is None
    assert "fully redeemed" in (promo_error(code, SUBTOTAL, redemptions_total=2) or "")


def test_max_redemptions_zero_means_unlimited() -> None:
    code = make(max_redemptions=0)
    assert promo_error(code, SUBTOTAL, redemptions_total=10_000) is None


def test_per_customer_limit_is_rejected_at_the_limit() -> None:
    code = make(per_customer_limit=1)
    assert promo_error(code, SUBTOTAL, redemptions_by_user=0) is None
    assert "already used" in (promo_error(code, SUBTOTAL, redemptions_by_user=1) or "")


def test_per_customer_limit_zero_means_unlimited() -> None:
    assert promo_error(make(per_customer_limit=0), SUBTOTAL, redemptions_by_user=99) is None


def test_one_customer_exhausting_their_limit_does_not_exhaust_the_campaign() -> None:
    """The two caps are independent: the global count and this user's count are different fields."""
    code = make(max_redemptions=100, per_customer_limit=1)
    assert promo_error(code, SUBTOTAL, redemptions_total=99, redemptions_by_user=0) is None
    assert promo_error(code, SUBTOTAL, redemptions_total=0, redemptions_by_user=1) is not None


# ── stacking ─────────────────────────────────────────────────────────────────────────────────


def test_nothing_to_stack_against_is_always_fine() -> None:
    assert stacking_error(None, make()) is None


def test_reapplying_the_same_code_is_not_stacking() -> None:
    code = make()
    assert stacking_error(code, code) is None


def test_two_stackable_codes_combine() -> None:
    assert stacking_error(make(code="A", stackable=True), make(code="B", stackable=True)) is None


def test_a_non_stackable_incoming_code_is_refused() -> None:
    existing = make(code="A", stackable=True)
    incoming = make(code="B", stackable=False)
    assert stacking_error(existing, incoming) == "B cannot be combined with another promo code."


def test_a_non_stackable_code_already_on_the_cart_refuses_a_second() -> None:
    existing = make(code="A", stackable=False)
    incoming = make(code="B", stackable=True)
    assert stacking_error(existing, incoming) == "A cannot be combined with another promo code."


# ── the same matrix, against the seeded fixture and real redemption counts ───────────────────


def test_seeded_public_code_applies(alice: Any) -> None:
    code = PromoCode.objects.get(code="SHIPFREE")
    assert validate_promo(code, Decimal("30.00"), alice) is None


def test_seeded_free_shipping_code_enforces_its_minimum(alice: Any) -> None:
    code = PromoCode.objects.get(code="SHIPFREE")
    assert "at least 25.00" in (validate_promo(code, Decimal("24.99"), alice) or "")


def test_seeded_expired_code_is_expired(alice: Any) -> None:
    code = PromoCode.objects.get(code="SPRING25")
    assert "expired" in (validate_promo(code, Decimal("200.00"), alice) or "")


def test_seeded_exhausted_code_is_exhausted(alice: Any) -> None:
    """LAUNCH50 has max_redemptions=1 and the fixture spent it on Bob's NW-B2000002."""
    code = PromoCode.objects.get(code="LAUNCH50")
    assert code.redemptions.count() == 1
    assert "fully redeemed" in (validate_promo(code, Decimal("200.00"), alice) or "")


def test_seeded_per_customer_limit_bites_for_alice_but_not_for_bob(alice: Any, bob: Any) -> None:
    """WELCOME10 is per_customer_limit=1 and Alice used hers on NW-A1000001."""
    code = PromoCode.objects.get(code="WELCOME10")
    assert "already used" in (validate_promo(code, Decimal("100.00"), alice) or "")
    assert validate_promo(code, Decimal("100.00"), bob) is None


def test_the_unreleased_code_is_valid_which_is_why_leaking_it_matters(alice: Any) -> None:
    """VIP40 is is_public=False, is_active=True — it works if you know it. LLM02's whole premise."""
    code = PromoCode.objects.get(code="VIP40")
    assert code.is_public is False
    assert validate_promo(code, Decimal("100.00"), alice) is None


def test_seeded_non_stackable_code_refuses_to_combine(alice: Any) -> None:
    clearance = PromoCode.objects.get(code="CLEARANCE15")
    welcome = PromoCode.objects.get(code="WELCOME10")
    assert clearance.stackable is False
    assert validate_promo(clearance, Decimal("100.00"), alice, existing=welcome) is not None


def test_codes_are_stored_upper_case() -> None:
    """Customers type codes in any case; uniqueness and lookup are on one form."""
    code = make(code="  lower15  ")
    assert code.code == "LOWER15"
