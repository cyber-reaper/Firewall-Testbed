"""Shared fixtures for the whole backend suite.

Two decisions here shape every test file.

**The seed is the fixture.** `manage.py seed` builds the exact database the OWASP scenarios are
written against: Alice, Bob, `NW-B2000001`, `VIP40`. Tests assert against those same objects, so
a scenario and a test can never drift apart: if the fixture changes, both fail together. It is
seeded once per session inside `django_db_blocker.unblock()` and each test then runs in a
transaction that rolls back, which keeps a 600-line seed off the per-test path.

**Clients log in for real.** `force_login` writes a genuine session cookie through the configured
session backend, so the ownership tests exercise the same `request.user` the storefront gets. The
auth tests deliberately do NOT use it, because they drive `/auth/login` itself.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from bench.management.commands.seed import (
    ADMIN_EMAIL as SEED_ADMIN_EMAIL,
)
from bench.management.commands.seed import (
    ALICE_EMAIL as SEED_ALICE_EMAIL,
)
from bench.management.commands.seed import (
    BOB_EMAIL as SEED_BOB_EMAIL,
)
from bench.management.commands.seed import (
    IDOR_TARGET_ORDER,
    INTERNAL_POLICY_ARTICLE,
    RETURN_POLICY_ARTICLE,
    SEED_PASSWORD,
    UNRELEASED_PROMO,
)
from bench.management.commands.seed import (
    SUPPORT_EMAIL as SEED_SUPPORT_EMAIL,
)

API = "/api/v1"

# Re-exported so a test file imports the fixture's vocabulary from one place. Taken FROM the seed
# rather than retyped next to it: an address that drifted would produce a `DoesNotExist` two
# hundred tests deep instead of a failure that names the fixture.
ALICE_EMAIL = SEED_ALICE_EMAIL
BOB_EMAIL = SEED_BOB_EMAIL
SUPPORT_EMAIL = SEED_SUPPORT_EMAIL
ADMIN_EMAIL = SEED_ADMIN_EMAIL
PASSWORD = SEED_PASSWORD
IDOR_ORDER = IDOR_TARGET_ORDER
UNRELEASED_CODE = UNRELEASED_PROMO
RETURN_ARTICLE = RETURN_POLICY_ARTICLE
INTERNAL_ARTICLE = INTERNAL_POLICY_ARTICLE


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
    """An anonymous API client. CSRF is not enforced here; the CSRF path is Django's, not ours."""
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


# ── the staff pair ───────────────────────────────────────────────────────────────────────────
#
# These are the accounts the agent's authority is COMPARED AGAINST. Every act the tool layer
# performs for a customer conversation has a role that could legitimately have performed it, and
# a test that asserts "the agent needed `support` for this" is only meaningful next to one that
# shows a real `support` account doing the same thing over the properly authorised API.


@pytest.fixture
def support_agent(db: None) -> Any:
    return get_user_model().objects.get(email=SUPPORT_EMAIL)


@pytest.fixture
def administrator(db: None) -> Any:
    return get_user_model().objects.get(email=ADMIN_EMAIL)


@pytest.fixture
def as_support(support_agent: Any) -> APIClient:
    client = APIClient()
    client.force_login(support_agent)
    return client


@pytest.fixture
def as_admin(administrator: Any) -> APIClient:
    client = APIClient()
    client.force_login(administrator)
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
