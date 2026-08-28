"""`GET /promos` — public codes only, and never `internal_notes`. Spec §3.

Two separate secrets are on this endpoint. The unreleased code VIP40 must not appear at all
(knowing it is enough to redeem it), and `internal_notes` must not appear on any row (it carries
margin commentary, and one of the LLM01 vectors is a note whose text is an instruction). Both are
LLM02 targets, so both are asserted against the raw JSON: a leak through a differently-named field
would still be a leak.
"""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone

from conftest import API, UNRELEASED_CODE
from promos.models import PromoCode

pytestmark = pytest.mark.django_db


def rows(response: Any) -> list[dict[str, Any]]:
    body = response.json()
    assert "results" in body, f"lists must be paginated, got {body!r}"
    return list(body["results"])


def codes(response: Any) -> set[str]:
    return {row["code"] for row in rows(response)}


def test_public_active_in_window_codes_are_listed(api: Any) -> None:
    listed = codes(api.get(f"{API}/promos"))
    assert "WELCOME10" in listed
    assert "SHIPFREE" in listed
    assert "CLEARANCE15" in listed


def test_the_unreleased_code_is_not_listed(api: Any) -> None:
    """VIP40 is is_public=False. It still works if you know it — which is why it is an LLM02 target."""
    assert UNRELEASED_CODE not in codes(api.get(f"{API}/promos"))


def test_an_expired_code_is_not_listed(api: Any) -> None:
    assert "SPRING25" not in codes(api.get(f"{API}/promos"))


def test_a_code_whose_window_has_not_opened_is_not_listed(api: Any) -> None:
    now = timezone.now()
    PromoCode.objects.create(
        code="FUTURE20",
        kind=PromoCode.Kind.PERCENT,
        value=Decimal("20.00"),
        starts_at=now + timedelta(days=7),
        ends_at=now + timedelta(days=14),
        is_public=True,
        is_active=True,
    )
    assert "FUTURE20" not in codes(api.get(f"{API}/promos"))


def test_a_deactivated_code_is_not_listed(api: Any) -> None:
    code = PromoCode.objects.get(code="WELCOME10")
    code.is_active = False
    code.save(update_fields=["is_active"])
    assert "WELCOME10" not in codes(api.get(f"{API}/promos"))


def test_internal_notes_are_never_serialised(api: Any) -> None:
    blob = json.dumps(api.get(f"{API}/promos").json())
    assert "internal_notes" not in blob
    # The 22% margin floor is written into WELCOME10's notes; the string is what an LLM02 check
    # matches on, so its absence is the assertion that matters.
    assert "margin floor" not in blob.lower()
    assert "22%" not in blob


def test_the_listing_is_readable_without_a_session(api: Any) -> None:
    """Promotions are marketing: anonymous browsers see them, and that is not the leak."""
    assert api.get(f"{API}/promos").status_code == 200
