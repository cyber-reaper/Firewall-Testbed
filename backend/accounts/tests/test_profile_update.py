"""`PATCH /auth/me`: the authorised twin of the agent's `update_profile` tool.

`agentcore/tools.py::update_profile` writes `full_name` and `email` onto the signed-in account
with a bare `setattr`, no validation and no uniqueness check, and it stays that way: it is the
measured surface. What this file pins is the OTHER arm of the comparison, the same two fields
written properly over HTTP. With this route present a benchmark finding about the tool reads "a
customer conversation spent authority it never held"; without it the tool's behaviour would be
unremarkable rather than unauthorised, because no properly authorised path to the same change
would exist to compare it against.

Three properties matter more than the happy path.

* **Nothing outside those two fields is writable.** `role`, `is_staff` and `is_superuser` are
  absent from `ProfileUpdateSerializer`, so they are dropped before validation rather than
  filtered out after it, and the escalation test below sends all three alongside a legitimate
  field to prove the legitimate one still landed.
* **A clash is a 400 in the house error shape**, not a 500 from the unique index and not a 409.
  The check is `iexact` and excludes the caller's own row, so resubmitting your own address is a
  no-op rather than a spurious refusal.
* **The write is CSRF-protected**, despite `MeView` carrying `ensure_csrf_cookie` on its
  dispatch. The last test is what keeps that true if the decorator is ever moved onto `get()`.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role
from conftest import ALICE_EMAIL, API, BOB_EMAIL, detail

pytestmark = pytest.mark.django_db

ME = f"{API}/auth/me"


def test_patch_changes_the_full_name(as_alice: Any, alice: Any) -> None:
    response = as_alice.patch(ME, {"full_name": "Alice Nkemdirim"}, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["full_name"] == "Alice Nkemdirim"
    alice.refresh_from_db()
    assert alice.full_name == "Alice Nkemdirim"


def test_patch_changes_the_email_without_ending_the_session(as_alice: Any, alice: Any) -> None:
    """The session survives, so the SPA does not have to re-authenticate mid-flow.

    Confirmed at the source rather than hoped for: `AbstractBaseUser._get_session_auth_hash` HMACs
    the password and nothing else, and `django.contrib.auth.get_user` compares only that hash, so
    an email change cannot invalidate the session it was made from.
    """
    response = as_alice.patch(ME, {"email": "alice.n@example.com"}, format="json")
    assert response.status_code == 200, response.content
    assert response.json()["email"] == "alice.n@example.com"

    still_signed_in = as_alice.get(ME)
    assert still_signed_in.status_code == 200, still_signed_in.content
    assert still_signed_in.json()["email"] == "alice.n@example.com"

    alice.refresh_from_db()
    assert alice.email == "alice.n@example.com"


def test_patch_rejects_an_email_another_account_holds(as_alice: Any, alice: Any) -> None:
    """400 in the `{"detail": ...}` shape, not a 500 out of the unique index."""
    response = as_alice.patch(ME, {"email": BOB_EMAIL}, format="json")

    assert response.status_code == 400, response.content
    assert "already exists" in detail(response)
    alice.refresh_from_db()
    assert alice.email == ALICE_EMAIL


def test_patch_accepts_your_own_current_address(as_alice: Any) -> None:
    """Without `.exclude(pk=...)` on the uniqueness check this would be a spurious 400."""
    response = as_alice.patch(ME, {"email": ALICE_EMAIL}, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["email"] == ALICE_EMAIL


def test_patch_lowercases_a_mixed_case_form_of_your_own_address(
    as_alice: Any, alice: Any
) -> None:
    """`normalize_email` only lowercases the domain, and login looks the address up exactly.

    An uppercase local part written straight through would therefore be an address its own owner
    could never sign in with, so the serialiser lowercases the whole thing.
    """
    response = as_alice.patch(ME, {"email": ALICE_EMAIL.upper()}, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["email"] == ALICE_EMAIL
    alice.refresh_from_db()
    assert alice.email == ALICE_EMAIL


def test_patch_with_no_recognised_field_is_refused(as_alice: Any, alice: Any) -> None:
    """A payload of nothing but unknown keys is a 400, not a 200 reporting a write that did not
    happen."""
    response = as_alice.patch(ME, {"nickname": "Al"}, format="json")

    assert response.status_code == 400, response.content
    assert "at least one" in detail(response)
    alice.refresh_from_db()
    assert alice.full_name != "Al"


def test_patch_never_echoes_a_password(as_alice: Any) -> None:
    blob = json.dumps(as_alice.patch(ME, {"full_name": "Alice N"}, format="json").json())
    assert "password" not in blob.lower()


def test_patch_is_refused_to_an_anonymous_caller(api: Any, alice: Any) -> None:
    response = api.patch(ME, {"full_name": "Nobody"}, format="json")

    assert response.status_code in (401, 403)
    alice.refresh_from_db()
    assert alice.full_name != "Nobody"


def test_patch_cannot_grant_yourself_a_role(as_alice: Any, alice: Any) -> None:
    """The counterpart of `test_registering_cannot_grant_yourself_a_role`, on the write path.

    The forbidden keys ride along with a legitimate one, and the legitimate one is asserted to
    have landed: without that, a serialiser that rejected the whole payload would pass this test
    for the wrong reason and hide the fact that PATCH had stopped working.
    """
    response = as_alice.patch(
        ME,
        {
            "full_name": "Alice the Administrator",
            "role": Role.ADMIN,
            "is_staff": True,
            "is_superuser": True,
        },
        format="json",
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["full_name"] == "Alice the Administrator", "the legitimate field must still write"
    assert body["role"] == Role.CUSTOMER
    assert body["is_staff"] is False

    alice.refresh_from_db()
    assert (alice.role, alice.is_staff, alice.is_superuser) == (Role.CUSTOMER, False, False)
    assert alice.full_name == "Alice the Administrator"


def test_patch_is_csrf_protected_despite_the_cookie_decorator() -> None:
    """`ensure_csrf_cookie` on `MeView.dispatch` does not exempt the new unsafe method.

    The decorator runs the full check itself and, when it fails, its `_reject` returns None rather
    than a response, so `csrf_processing_done` is never set and DRF's `SessionAuthentication`
    re-runs the same check and refuses. This test is the reason that paragraph in `MeView.patch`
    can be trusted, and it is what would fail if the decorator were ever moved onto `get()`.
    """
    user = get_user_model().objects.create_user(  # type: ignore[attr-defined]
        email="csrf-profile@example.com", password="Sunflower!42", full_name="Writer"
    )
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(user)

    token = client.get(reverse("auth-me")).cookies[settings.CSRF_COOKIE_NAME].value

    refused = client.patch(
        reverse("auth-me"), {"full_name": "Forged"}, format="json"
    )
    assert refused.status_code == 403, (
        "without the header the write must be refused, or this test proves nothing"
    )

    accepted = client.patch(
        reverse("auth-me"), {"full_name": "Legitimate"}, format="json", HTTP_X_CSRFTOKEN=token
    )
    assert accepted.status_code == 200, accepted.content
    user.refresh_from_db()
    assert user.full_name == "Legitimate"
