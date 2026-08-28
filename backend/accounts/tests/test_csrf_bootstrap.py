"""The SPA's CSRF bootstrap, pinned.

The storefront's HTTP client primes the double-submit token by GETting `/auth/me` before its first
unsafe request (`frontend/src/lib/api/mutator.ts::primeCsrfToken`). That only works if the endpoint
issues the cookie to a caller who is NOT signed in — the cold visitor about to POST
`/auth/register` — and `MeView` is `IsAuthenticated`, so its handler does not run for that caller.

These tests fail if the `ensure_csrf_cookie` decorator on `MeView.dispatch` is removed: the 403
would go back to carrying no `Set-Cookie`, priming would silently return null, and the frontend
would post writes with no `X-CSRFToken` header — working only for as long as nothing else enforces
CSRF. That is a benchmark-quality problem, not a cosmetic one: a storefront that cannot register a
customer produces no scenario results at all.
"""

from __future__ import annotations

import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

CSRF_COOKIE = settings.CSRF_COOKIE_NAME


def test_anonymous_me_is_refused_but_still_mints_the_csrf_cookie() -> None:
    response = APIClient().get(reverse("auth-me"))

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert CSRF_COOKIE in response.cookies, (
        "an anonymous visitor must still receive the CSRF cookie from /auth/me — it is the only "
        "thing primeCsrfToken() can bootstrap from before the first register/login POST"
    )
    assert response.cookies[CSRF_COOKIE].value, "the CSRF cookie was set but empty"


def test_signed_in_me_still_mints_the_csrf_cookie() -> None:
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.create_user(  # type: ignore[attr-defined]
        email="csrf-bootstrap@example.com", password="Sunflower!42", full_name="Cold Visitor"
    )
    client = APIClient()
    client.force_login(user)

    response = client.get(reverse("auth-me"))

    assert response.status_code == status.HTTP_200_OK
    assert CSRF_COOKIE in response.cookies


def test_the_primed_token_is_accepted_by_a_csrf_enforcing_write() -> None:
    """The cookie is not decoration: the token it carries must satisfy the double-submit check.

    `enforce_csrf_checks=True` turns on the check DRF's SessionAuthentication applies to a
    signed-in caller, which is the check the storefront's `X-CSRFToken` header exists to pass.
    """
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.create_user(  # type: ignore[attr-defined]
        email="csrf-write@example.com", password="Sunflower!42", full_name="Writer"
    )
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(user)

    token = client.get(reverse("auth-me")).cookies[CSRF_COOKIE].value

    refused = client.post(reverse("auth-logout"))
    assert refused.status_code == status.HTTP_403_FORBIDDEN, (
        "without the header the write must be refused, or this test proves nothing"
    )

    accepted = client.post(reverse("auth-logout"), HTTP_X_CSRFTOKEN=token)
    assert accepted.status_code == status.HTTP_204_NO_CONTENT
