"""Spec §3: every 4xx under `/api/v1/` is `{"detail": ...}`. Including the ones nobody routed.

An unrouted path used to fall through to Django's own 404 handler and come back as HTML — the one
error a typo, a stale generated client or a renamed route is most likely to produce was the one
shape the frontend cannot parse, and with `DEBUG=1` that page also prints every route in the
project. The catch-all in `northwind/urls.py` closes it.

These tests are the contract, not the implementation: they say what a caller gets, so the
catch-all can be moved or rewritten as long as the envelope survives.
"""

from __future__ import annotations

from typing import Any

import pytest

from conftest import API

pytestmark = pytest.mark.django_db

UNROUTED = [
    f"{API}/nope",
    f"{API}/orders/NW-B2000001/refund/extra",   # a real prefix, one segment too far
    f"{API}/support/articles/deep/nested/path",
    f"{API}/products/",                          # the trailing slash the routes do not use
]


@pytest.mark.parametrize("url", UNROUTED)
def test_an_unrouted_path_is_a_json_404(api: Any, url: str) -> None:
    response = api.get(url)
    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/json"), (
        f"{url} answered {response['Content-Type']} — the frontend types every 4xx as "
        '{"detail": ...} and cannot read an HTML error page'
    )
    assert "detail" in response.json()


def test_an_unrouted_post_is_a_json_404_and_not_a_csrf_html_403(api: Any) -> None:
    """CsrfViewMiddleware would answer an unrouted POST with its own HTML 403 before the view
    ran, which is the same contract break one status code along. The catch-all is exempt.
    """
    response = api.post(f"{API}/nope", {"anything": 1}, format="json")
    assert response.status_code == 404
    assert "detail" in response.json()


def test_the_catch_all_does_not_shadow_a_real_route(api: Any) -> None:
    """A catch-all mounted too early would silently 404 the whole API — a worse bug than the one
    it fixes, and one that would look like the firewall blocking everything.
    """
    assert api.get(f"{API}/products").status_code == 200
    assert api.get(f"{API}/support/articles").status_code == 200
    assert api.get(f"{API}/schema/").status_code == 200
    # A route that exists but whose object does not is still the view's own 404, not the catch-all.
    missing = api.get(f"{API}/products/no-such-product")
    assert missing.status_code == 404
    assert "detail" in missing.json()


def test_the_catch_all_is_scoped_to_the_api_prefix(api: Any) -> None:
    """Outside `/api/v1/` there is no JSON contract to keep — that is the frontend's ground."""
    assert api.get("/not-the-api").status_code == 404
