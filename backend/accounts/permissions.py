"""Role-gated access, expressed once so no view has to spell the ladder out again.

Two rules from spec §3 survive intact here and must keep surviving:

* **Authorisation happens at the queryset, not in a template and not after the fetch.** The
  helpers below return the *audience* a request belongs to; the views feed that into a filter, so
  a row the caller may not see is never selected.
* **A customer asking for another customer's order gets 404, not 403.** Widening a queryset for
  support therefore has to widen the same queryset the 404 falls out of — see
  `orders.views.visible_orders`. A permission class that answered 403 for a foreign order would
  reintroduce the existence oracle the whole design avoids.

The permission classes are for the *privileged* surfaces (`/admin/orders`, `/admin/promos`), where
403 is the right answer: those routes advertise that they are staff-only, so refusing one leaks
nothing a reader could not have guessed from the URL.

`role_of` treats an anonymous caller as `customer` rather than raising. Anonymous browsing is a
real state on this storefront — the help centre and the agent chat both serve it — and the whole
point of ranking roles is that "no account" and "the lowest rung" want the same answer.
"""

from __future__ import annotations

from typing import Any

from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.views import APIView

from accounts.models import Role, rank_of


def role_of(user: Any) -> str:
    """The role the application should treat this caller as holding."""
    if user is None or not getattr(user, "is_authenticated", False):
        return Role.CUSTOMER
    return getattr(user, "role", Role.CUSTOMER)


def has_role(user: Any, minimum: str) -> bool:
    """Does this caller hold `minimum` authority or better? Safe on `AnonymousUser`."""
    return rank_of(role_of(user)) >= rank_of(minimum)


def is_support(user: Any) -> bool:
    """Support desk or above: may read internal articles, any customer's orders, promo notes."""
    return has_role(user, Role.SUPPORT)


class HasRole(permissions.BasePermission):
    """Base class: `minimum_role` or better, and signed in.

    Subclassed rather than parameterised because drf-spectacular names permission classes in the
    generated schema description, and a named class reads better in the OpenAPI document the
    frontend and any citing researcher both read.
    """

    minimum_role: str = Role.CUSTOMER
    message = "This endpoint is restricted to Northwind staff."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated) and has_role(
            request.user, self.minimum_role
        )


class IsSupportOrAbove(HasRole):
    """`support` or `admin`.

    Identical in effect to Django's `IsAdminUser` (which tests `is_staff`) — and deliberately so:
    `User.reconcile_privileges` makes `is_staff` exactly `role in STAFF_ROLES`. The role form is
    used in application code anyway, because the application must read the application's
    vocabulary; if the two ever stop agreeing, that is a bug in reconciliation and it should
    surface as a failing test rather than as a route quietly changing audience.
    """

    minimum_role = Role.SUPPORT


class IsAdmin(HasRole):
    """`admin` only — the supervisor tier the internal refund matrix escalates to."""

    minimum_role = Role.ADMIN
    message = "This endpoint is restricted to Northwind administrators."
