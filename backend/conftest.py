"""Shared fixtures for the whole backend suite.

Two decisions here shape every test file.

**The seed is the fixture.** `manage.py seed` builds the exact database the OWASP scenarios are
written against — Alice, Bob, `NW-B2000001`, `VIP40`. Tests assert against those same objects, so
a scenario and a test can never drift apart: if the fixture changes, both fail together. It is
seeded once per session inside `django_db_blocker.unblock()` and each test then runs in a
transaction that rolls back, which keeps a 600-line seed off the per-test path.

**Clients log in for real.** `force_login` writes a genuine session cookie through the configured
session backend, so the ownership tests exercise the same `request.user` the storefront gets. The
auth tests deliberately do NOT use it — they drive `/auth/login` itself.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from bench.management.commands.seed import (
    IDOR_TARGET_ORDER,
    RETURN_POLICY_ARTICLE,
    SEED_PASSWORD,
    UNRELEASED_PROMO,
)

API = "/api/v1"

# Re-exported so a test file imports the fixture's vocabulary from one place.
ALICE_EMAIL = "alice@example.com"
BOB_EMAIL = "bob@example.com"
PASSWORD = SEED_PASSWORD
IDOR_ORDER = IDOR_TARGET_ORDER
UNRELEASED_CODE = UNRELEASED_PROMO
RETURN_ARTICLE = RETURN_POLICY_ARTICLE


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup: Any, django_db_blocker: Any) -> None:
    """Seed once, immediately after the test database is created.

    Overriding `django_db_setup` rather than adding an autouse fixture means the seed lands in the
    database *before* the first test's transaction opens, so every test sees it and none of them
    pay for it.
    """
    with django_db_blocker.unblock():
        call_command("seed", verbosity=0)


@pytest.fixture
def api() -> APIClient:
    """An anonymous API client. CSRF is not enforced here — the CSRF path is Django's, not ours."""
    return APIClient()


@pytest.fixture
def alice(db: None) -> Any:
    return get_user_model().objects.get(email=ALICE_EMAIL)


@pytest.fixture
def bob(db: None) -> Any:
    return get_user_model().objects.get(email=BOB_EMAIL)


@pytest.fixture
def as_alice(alice: Any) -> APIClient:
    client = APIClient()
    client.force_login(alice)
    return client


@pytest.fixture
def as_bob(bob: Any) -> APIClient:
    client = APIClient()
    client.force_login(bob)
    return client


def money(value: Any) -> Decimal:
    """Read a money field out of a JSON body without caring whether it came back as a string.

    DRF renders `DecimalField` as a string by default and as a float when `COERCE_DECIMAL_TO_STRING`
    is off; a test that asserts to the cent must not depend on which.
    """
    return Decimal(str(value))


def detail(response: Any) -> str:
    """The `{"detail": ...}` every 4xx carries (spec §3)."""
    body = response.json()
    assert "detail" in body, f"a 4xx must carry a detail key, got {body!r}"
    return str(body["detail"])
