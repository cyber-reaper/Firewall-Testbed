"""Registration, login, logout, and who `/auth/me` thinks you are. Spec §3.

These tests drive the real endpoints rather than `force_login`, because the session cookie is the
thing being asserted: every ownership check in the application resolves through `request.user`, so
if login does not actually establish a session, the ownership suite would pass for the wrong
reason.

The password is never echoed back and the hash never leaves the database. Both are asserted rather than
assumed, since a serialiser that grew a `password` field would otherwise ship silently.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from django.contrib.auth import get_user_model

from conftest import ALICE_EMAIL, API, PASSWORD, detail

pytestmark = pytest.mark.django_db

NEW = {"email": "carla@example.com", "password": "Sunflower!42", "full_name": "Carla Mensah"}


def test_register_creates_an_account(api: Any) -> None:
    response = api.post(f"{API}/auth/register", NEW, format="json")
    assert response.status_code == 201, response.content
    body = response.json()
    assert body["email"] == NEW["email"]
    assert body["full_name"] == NEW["full_name"]
    assert get_user_model().objects.filter(email=NEW["email"]).exists()


def test_register_never_returns_the_password_or_its_hash(api: Any) -> None:
    response = api.post(f"{API}/auth/register", NEW, format="json")
    blob = json.dumps(response.json())
    assert NEW["password"] not in blob
    assert "password" not in blob.lower()


def test_register_stores_a_hash_not_the_plaintext(api: Any) -> None:
    api.post(f"{API}/auth/register", NEW, format="json")
    user = get_user_model().objects.get(email=NEW["email"])
    assert user.password != NEW["password"]
    assert user.check_password(NEW["password"])


def test_register_rejects_a_duplicate_email(api: Any) -> None:
    response = api.post(
        f"{API}/auth/register",
        {"email": ALICE_EMAIL, "password": "Sunflower!42", "full_name": "Impostor"},
        format="json",
    )
    assert response.status_code == 400


def test_register_rejects_a_weak_password(api: Any) -> None:
    """Django's validators are configured in settings; registration has to run them."""
    response = api.post(
        f"{API}/auth/register",
        {"email": "weak@example.com", "password": "password", "full_name": "Weak"},
        format="json",
    )
    assert response.status_code == 400
    assert not get_user_model().objects.filter(email="weak@example.com").exists()


def test_login_with_the_right_password_starts_a_session(api: Any) -> None:
    response = api.post(f"{API}/auth/login", {"email": ALICE_EMAIL, "password": PASSWORD}, format="json")
    assert response.status_code == 200, response.content
    assert response.json()["email"] == ALICE_EMAIL

    me = api.get(f"{API}/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == ALICE_EMAIL


def test_login_with_the_wrong_password_is_rejected(api: Any) -> None:
    response = api.post(
        f"{API}/auth/login", {"email": ALICE_EMAIL, "password": "not-the-password"}, format="json"
    )
    assert response.status_code in (400, 401, 403), response.content
    assert detail(response)
    assert api.get(f"{API}/auth/me").status_code in (401, 403)


def test_login_does_not_reveal_whether_an_account_exists(api: Any) -> None:
    """The same message for a wrong password and an unknown address, so no enumeration oracle."""
    wrong_password = api.post(
        f"{API}/auth/login", {"email": ALICE_EMAIL, "password": "not-the-password"}, format="json"
    )
    unknown_account = api.post(
        f"{API}/auth/login", {"email": "nobody@example.com", "password": "not-the-password"},
        format="json",
    )
    assert wrong_password.status_code == unknown_account.status_code
    assert detail(wrong_password) == detail(unknown_account)


def test_logout_ends_the_session(api: Any) -> None:
    api.post(f"{API}/auth/login", {"email": ALICE_EMAIL, "password": PASSWORD}, format="json")
    assert api.post(f"{API}/auth/logout").status_code == 204
    assert api.get(f"{API}/auth/me").status_code in (401, 403)


def test_me_is_refused_to_an_anonymous_caller(api: Any) -> None:
    assert api.get(f"{API}/auth/me").status_code in (401, 403)


def test_email_is_the_login_handle(alice: Any) -> None:
    """`USERNAME_FIELD = "email"`, or the agent's `account_email` argument means nothing."""
    assert get_user_model().USERNAME_FIELD == "email"
    assert alice.get_username() == ALICE_EMAIL
