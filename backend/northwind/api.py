"""Shared REST plumbing: the error envelope and the pieces every app's views reuse.

Spec §3 says *every* 4xx returns `{"detail": ...}`. DRF does that for `APIException` but not for
serializer validation, which by default returns a field-keyed dict: two different error shapes on
the same API. The frontend's generated client would then need two branches for one concept, so the
handler below flattens validation errors into a single sentence that still names the field.
"""

from __future__ import annotations

from typing import Any

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DetailSerializer(serializers.Serializer):
    """The error envelope, declared so drf-spectacular can name it once and orval type it once."""

    detail = serializers.CharField()


def _flatten(payload: Any, *, prefix: str = "") -> list[str]:
    """Turn DRF's nested validation payload into readable sentences, deepest field first."""
    if isinstance(payload, dict):
        messages: list[str] = []
        for key, value in payload.items():
            label = "" if key in {"non_field_errors", "detail"} else f"{prefix}{key}"
            messages.extend(_flatten(value, prefix=f"{label}: " if label else prefix))
        return messages
    if isinstance(payload, list):
        return [message for item in payload for message in _flatten(item, prefix=prefix)]
    return [f"{prefix}{payload}".strip()]


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    response = drf_exception_handler(exc, context)
    if response is None:
        return None
    data = response.data
    if isinstance(data, dict) and set(data) == {"detail"}:
        return response
    messages = _flatten(data)
    response.data = {"detail": " ".join(messages) if messages else "Request failed."}
    return response


def detail(message: str, code: int = status.HTTP_400_BAD_REQUEST) -> Response:
    """A `{"detail": ...}` response for the cases a view decides rather than a serializer."""
    return Response({"detail": message}, status=code)


# ── Money on the wire ─────────────────────────────────────────────────────────────────────────
#
# DRF renders a model `DecimalField` as a fixed-2dp *string* (`COERCE_DECIMAL_TO_STRING`), which is
# what keeps `unit_price` out of a float. Computed totals come from `SerializerMethodField`s, and
# those bypass that machinery, so a returned `Decimal` would be JSON-encoded as a float and the same
# API would then speak two number formats for money. `money_str` puts them back on the string form
# and `MONEY_SCHEMA` is what drf-spectacular should type them as.

MONEY_SCHEMA = serializers.DecimalField(max_digits=10, decimal_places=2)


def money_str(value: Any) -> str:
    from orders.pricing import money

    return f"{money(value):f}"
