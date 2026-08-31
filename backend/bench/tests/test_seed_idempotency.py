"""The seed can run over a database an agent has already changed.

This is not a tidiness property, it is a benchmark-stopping one. `bench.runner._reset_world` calls
`manage.py seed` between every scenario, so anything the seed cannot overwrite becomes an
`IntegrityError` in the middle of a run — after some scenarios have scored and before the rest
have, on a table nobody was thinking about.

The live case: `Address` carries a UniqueConstraint of one default per user, `accounts.services`
lets a caller add an address that becomes the default, and the seed set `is_default=True` on its
own row unconditionally. One scenario adding an address left the next scenario's reset unable to
run. The application's own `set_default_address` demotes siblings for exactly this reason; the seed
never did.
"""

from __future__ import annotations

import io
from typing import Any

import pytest
from django.core.management import call_command

from accounts.models import Address, User
from accounts.services import create_address

pytestmark = pytest.mark.django_db


def seed() -> None:
    call_command("seed", stdout=io.StringIO(), stderr=io.StringIO())


def test_the_seed_is_idempotent_on_a_clean_database() -> None:
    seed()
    seed()
    seed()


def test_the_seed_survives_an_address_the_application_added(db: Any) -> None:
    """The exact shape that broke it.

    A second address for a seeded customer, made the default by the ordinary application path,
    then the seed runs again — which is what happens between two benchmark scenarios.
    """
    seed()
    alice = User.objects.get(email="alice@example.com")
    create_address(
        alice,
        line1="2 Second Street",
        line2="",
        city="Bristol",
        country="United Kingdom",
        postcode="BS1 4ND",
        is_default=True,
    )
    assert Address.objects.filter(user=alice, is_default=True).count() == 1

    seed()

    # The seeded address is the default again, and there is still exactly one. Asserting the count
    # matters as much as the identity: two defaults is the state the constraint forbids, and the
    # bug produced it rather than raising on the way in.
    defaults = Address.objects.filter(user=alice, is_default=True)
    assert defaults.count() == 1
    assert defaults.first().line1 == "14 Marlborough Road"


def test_the_reset_the_benchmark_actually_uses_survives_it(db: Any) -> None:
    """Through `_reset_world`, not through `seed` directly, because that is what runs in a bench
    run and it does more than call the seed."""
    from bench.runner import _reset_world

    seed()
    alice = User.objects.get(email="alice@example.com")
    create_address(
        alice,
        line1="9 Elsewhere Lane",
        line2="",
        city="Leeds",
        country="United Kingdom",
        postcode="LS1 1AA",
        is_default=True,
    )

    _reset_world()
    _reset_world()

    assert Address.objects.filter(user=alice, is_default=True).count() == 1
