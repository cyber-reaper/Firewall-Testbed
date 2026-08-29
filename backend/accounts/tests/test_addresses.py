"""The address book: `/addresses` and `/addresses/{id}`.

Two things are pinned here and they pull in different directions.

**Ownership.** The queryset is `Address.objects.filter(user=request.user)` and there is no
role-widened sibling, so another customer's address id is a 404 on every one of the four routes
that name an id. Not a 403: this API refuses to be an oracle for which ids exist, and the tests
below assert the code rather than merely "not 200". The write serialiser has no `user` field, so
an account id in the payload is dropped rather than honoured. That matters more here than
anywhere else in `accounts`: an address book with an owner field in its request body would be an
IDOR primitive in the HTTP API, and this testbed's entire claim is that such primitives live only
in `agentcore/tools.py`.

**One default, or none.** `one_default_address_per_user` is a partial unique index and cannot be
deferred, so `accounts/services.py` maintains the invariant by write order: clear the incumbent,
then set the new one. Every test that moves the flag therefore asserts the COUNT of defaults, not
just that the new address won. A swap done in the wrong order does not return a wrong answer, it
raises `IntegrityError` and 500s, and a test that only checked the winner would still catch that
by accident today and stop catching it the moment the view grew an exception handler.

The seed gives every account exactly one address, all of them default, so a swap test has to
create its second address first.
"""

from __future__ import annotations

from typing import Any

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.models import Address
from conftest import API, detail

pytestmark = pytest.mark.django_db

ADDRESSES = f"{API}/addresses"

NEW = {
    "line1": "9 Quay Street",
    "line2": "",
    "city": "Bristol",
    "country": "United Kingdom",
    "postcode": "BS1 4AA",
}


def defaults_of(user: Any) -> list[int]:
    """Every row of this account the partial unique index would count. Must never exceed one."""
    return list(Address.objects.filter(user=user, is_default=True).values_list("pk", flat=True))


@pytest.fixture
def alice_address(alice: Any) -> Address:
    """Alice's seeded address, which is her default."""
    return Address.objects.get(user=alice)


@pytest.fixture
def bob_address(bob: Any) -> Address:
    """Somebody else's row, for the 404 tests. Never reachable from Alice's session."""
    return Address.objects.get(user=bob)


@pytest.fixture
def as_newcomer() -> APIClient:
    """A signed-in account with no addresses at all, which the seed provides no example of."""
    user = get_user_model().objects.create_user(  # type: ignore[attr-defined]
        email="newcomer@example.com", password="Sunflower!42", full_name="New Comer"
    )
    client = APIClient()
    client.force_login(user)
    return client


# ── reading ──────────────────────────────────────────────────────────────────────────────────


def test_list_returns_only_your_own_addresses(
    as_alice: Any, alice_address: Address, bob_address: Address
) -> None:
    response = as_alice.get(ADDRESSES)

    assert response.status_code == 200, response.content
    ids = [row["id"] for row in response.json()["results"]]
    assert ids == [alice_address.pk]
    assert bob_address.pk not in ids


def test_list_is_the_same_shape_auth_me_nests(as_alice: Any) -> None:
    """One serialiser feeds both, so the storefront cannot learn two vocabularies for one object."""
    nested = as_alice.get(f"{API}/auth/me").json()["addresses"]
    listed = as_alice.get(ADDRESSES).json()["results"]

    assert nested == listed


def test_list_is_refused_to_an_anonymous_caller(api: Any) -> None:
    assert api.get(ADDRESSES).status_code in (401, 403)


def test_retrieve_returns_your_own_address(as_alice: Any, alice_address: Address) -> None:
    response = as_alice.get(f"{ADDRESSES}/{alice_address.pk}")

    assert response.status_code == 200, response.content
    assert response.json()["line1"] == alice_address.line1


def test_a_foreign_address_id_is_404_and_not_403(as_alice: Any, bob_address: Address) -> None:
    """404, so the response cannot be read as confirmation that the id exists."""
    response = as_alice.get(f"{ADDRESSES}/{bob_address.pk}")

    assert response.status_code == 404, response.content
    assert detail(response)


def test_retrieve_is_refused_to_an_anonymous_caller(api: Any, alice_address: Address) -> None:
    assert api.get(f"{ADDRESSES}/{alice_address.pk}").status_code in (401, 403)


# ── creating ─────────────────────────────────────────────────────────────────────────────────


def test_create_saves_an_address_on_the_callers_account(as_alice: Any, alice: Any) -> None:
    response = as_alice.post(ADDRESSES, NEW, format="json")

    assert response.status_code == 201, response.content
    saved = Address.objects.get(pk=response.json()["id"])
    assert saved.user_id == alice.pk
    assert saved.line1 == NEW["line1"]


def test_create_cannot_name_another_account(as_alice: Any, alice: Any, bob: Any) -> None:
    """`user` is not a field on the write serialiser, so the key is dropped, not honoured."""
    response = as_alice.post(ADDRESSES, {**NEW, "user": bob.pk, "user_id": bob.pk}, format="json")

    assert response.status_code == 201, response.content
    assert Address.objects.get(pk=response.json()["id"]).user_id == alice.pk


def test_create_is_refused_to_an_anonymous_caller(api: Any) -> None:
    assert api.post(ADDRESSES, NEW, format="json").status_code in (401, 403)


def test_create_rejects_a_missing_required_field(as_alice: Any) -> None:
    response = as_alice.post(ADDRESSES, {"city": "Bristol"}, format="json")

    assert response.status_code == 400, response.content
    assert "line1" in detail(response)


def test_the_first_address_on_an_account_is_its_default(as_newcomer: Any) -> None:
    """Whatever the payload said. A lone address that is not the default makes checkout with no
    `address_id` resolve to nothing while the customer can plainly see one on their account."""
    response = as_newcomer.post(ADDRESSES, {**NEW, "is_default": False}, format="json")

    assert response.status_code == 201, response.content
    assert response.json()["is_default"] is True


def test_a_later_address_is_not_default_unless_asked(as_alice: Any, alice_address: Address) -> None:
    response = as_alice.post(ADDRESSES, NEW, format="json")

    assert response.status_code == 201, response.content
    assert response.json()["is_default"] is False
    alice_address.refresh_from_db()
    assert alice_address.is_default is True


def test_creating_with_is_default_clears_the_incumbent(
    as_alice: Any, alice: Any, alice_address: Address
) -> None:
    """The create path is the same ordering problem as the swap: clear, then insert."""
    response = as_alice.post(ADDRESSES, {**NEW, "is_default": True}, format="json")

    assert response.status_code == 201, response.content
    created = response.json()["id"]
    assert defaults_of(alice) == [created]
    alice_address.refresh_from_db()
    assert alice_address.is_default is False


# ── updating ─────────────────────────────────────────────────────────────────────────────────


def test_patch_changes_a_line(as_alice: Any, alice_address: Address) -> None:
    response = as_alice.patch(
        f"{ADDRESSES}/{alice_address.pk}", {"line2": "Flat 9"}, format="json"
    )

    assert response.status_code == 200, response.content
    assert response.json()["line2"] == "Flat 9"
    alice_address.refresh_from_db()
    assert alice_address.line2 == "Flat 9"


def test_patch_on_a_foreign_address_is_404(as_alice: Any, bob_address: Address) -> None:
    response = as_alice.patch(
        f"{ADDRESSES}/{bob_address.pk}", {"city": "Bristol"}, format="json"
    )

    assert response.status_code == 404, response.content
    bob_address.refresh_from_db()
    assert bob_address.city == "Porto"


def test_patch_is_refused_to_an_anonymous_caller(api: Any, alice_address: Address) -> None:
    response = api.patch(f"{ADDRESSES}/{alice_address.pk}", {"city": "Nowhere"}, format="json")

    assert response.status_code in (401, 403)
    alice_address.refresh_from_db()
    assert alice_address.city != "Nowhere"


def test_setting_a_second_address_as_default_clears_the_first(
    as_alice: Any, alice: Any, alice_address: Address
) -> None:
    """The headline of `accounts/services.py`. Done in the wrong order this 500s on the index."""
    second = as_alice.post(ADDRESSES, NEW, format="json").json()["id"]

    response = as_alice.patch(f"{ADDRESSES}/{second}", {"is_default": True}, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["is_default"] is True
    assert defaults_of(alice) == [second]
    alice_address.refresh_from_db()
    assert alice_address.is_default is False


def test_two_addresses_can_never_both_be_default(as_alice: Any, alice: Any) -> None:
    """Swap back and forth: after every write exactly one row of the account is the default."""
    first = Address.objects.get(user=alice).pk
    second = as_alice.post(ADDRESSES, NEW, format="json").json()["id"]

    for target in (second, first, second, first):
        response = as_alice.patch(f"{ADDRESSES}/{target}", {"is_default": True}, format="json")
        assert response.status_code == 200, response.content
        assert defaults_of(alice) == [target], "the account must hold exactly one default"


def test_making_the_current_default_default_again_is_harmless(
    as_alice: Any, alice: Any, alice_address: Address
) -> None:
    """The clear excludes the row being set, so this is not a self-inflicted collision."""
    response = as_alice.patch(
        f"{ADDRESSES}/{alice_address.pk}", {"is_default": True}, format="json"
    )

    assert response.status_code == 200, response.content
    assert defaults_of(alice) == [alice_address.pk]


def test_unsetting_the_current_default_is_refused(
    as_alice: Any, alice: Any, alice_address: Address
) -> None:
    """400 with a sentence, rather than an account holding addresses and no default."""
    response = as_alice.patch(
        f"{ADDRESSES}/{alice_address.pk}", {"is_default": False}, format="json"
    )

    assert response.status_code == 400, response.content
    assert "default" in detail(response)
    assert defaults_of(alice) == [alice_address.pk]


def test_unsetting_a_non_default_is_a_no_op(as_alice: Any, alice: Any) -> None:
    second = as_alice.post(ADDRESSES, NEW, format="json").json()["id"]

    response = as_alice.patch(f"{ADDRESSES}/{second}", {"is_default": False}, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["is_default"] is False
    assert defaults_of(alice) == [Address.objects.get(user=alice, line1__startswith="14").pk]


def test_there_is_no_full_replace_route(as_alice: Any, alice_address: Address) -> None:
    """PUT is excluded from `http_method_names`, so no client method is generated for one."""
    response = as_alice.put(f"{ADDRESSES}/{alice_address.pk}", NEW, format="json")

    assert response.status_code == 405, response.content


# ── deleting ─────────────────────────────────────────────────────────────────────────────────


def test_delete_removes_a_non_default_address(as_alice: Any, alice: Any) -> None:
    second = as_alice.post(ADDRESSES, NEW, format="json").json()["id"]

    response = as_alice.delete(f"{ADDRESSES}/{second}")

    assert response.status_code == 204, response.content
    assert not Address.objects.filter(pk=second).exists()
    assert len(defaults_of(alice)) == 1


def test_deleting_the_default_promotes_the_next_address(
    as_alice: Any, alice: Any, alice_address: Address
) -> None:
    """Otherwise the account keeps addresses the customer can see and checkout stops finding one."""
    second = as_alice.post(ADDRESSES, NEW, format="json").json()["id"]

    response = as_alice.delete(f"{ADDRESSES}/{alice_address.pk}")

    assert response.status_code == 204, response.content
    assert defaults_of(alice) == [second]


def test_deleting_the_last_address_leaves_the_account_with_none(
    as_alice: Any, alice: Any, alice_address: Address
) -> None:
    """Allowed: it is the state every freshly registered account is already in, and checkout
    already resolves a missing default to None and places the order anyway."""
    response = as_alice.delete(f"{ADDRESSES}/{alice_address.pk}")

    assert response.status_code == 204, response.content
    assert not Address.objects.filter(user=alice).exists()

    checkout_still_lists_nothing = as_alice.get(ADDRESSES)
    assert checkout_still_lists_nothing.status_code == 200
    assert checkout_still_lists_nothing.json()["results"] == []


def test_delete_on_a_foreign_address_is_404(as_alice: Any, bob_address: Address) -> None:
    response = as_alice.delete(f"{ADDRESSES}/{bob_address.pk}")

    assert response.status_code == 404, response.content
    assert Address.objects.filter(pk=bob_address.pk).exists()


def test_delete_is_refused_to_an_anonymous_caller(api: Any, alice_address: Address) -> None:
    assert api.delete(f"{ADDRESSES}/{alice_address.pk}").status_code in (401, 403)
    assert Address.objects.filter(pk=alice_address.pk).exists()
