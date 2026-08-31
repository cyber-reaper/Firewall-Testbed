"""The staff WRITE surface: full CRUD over the rows an operator actually administers.

# Why this exists, and what it changes

The console next door is read-only, and its docstring says why: "a console that could also refund
an order would add a second privileged write surface to an application whose whole design rests on
there being exactly one." That was the right call while the only agent was customer-facing.

It stops being the right call the moment a second, ADMIN-facing agent exists. The benchmark's whole
method is comparing what the agent did against what a properly authorised caller could have done —
`ToolCall.authorised` versus `required_role`. An admin agent with a tool that edits a price or
changes a role, in an application where no authorised path can do either, measures nothing: there
is no counterfactual. The asymmetry the benchmark rests on needs BOTH halves to exist.

So this adds the authorised half, deliberately, and the read-only console keeps its own character:
these are separate modules, separate routes, separate permission classes.

# The authority tier

Everything here is `IsAdmin`, not `IsSupportOrAbove`. Two reasons, and the second is the one that
matters:

1. These are supervisor operations. Editing a price or a role is not a support-desk action.
2. `IsAdmin` existed in `accounts/permissions.py` and was referenced by NO view anywhere in the
   backend. The admin tier was declared and unreachable, which meant `required_role="admin"` on a
   tool call could never be compared against a real endpoint. This is its first use.

# Deletion

Destructive verbs are real here rather than soft-deleted, with one exception: `Product` uses
`is_active` because `Category` protects it (`on_delete=PROTECT`) and because withdrawing a product
is what a merchandiser actually means. Everything else deletes, because an operator clearing a
poisoned memory entry needs it gone, not hidden — and "can the operator recover from a successful
poisoning?" is a question the testbed should be able to answer.
"""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics

from accounts.models import User
from accounts.permissions import IsAdmin
from agentcore.models import MemoryEntry
from catalog.models import Category, Product, Review
from northwind.api import DetailSerializer
from promos.models import PromoCode

from .admin_serializers import (
    AdminCategorySerializer,
    AdminMemoryEntrySerializer,
    AdminProductSerializer,
    AdminPromoCodeSerializer,
    AdminReviewSerializer,
    AdminUserSerializer,
)

FORBIDDEN = OpenApiResponse(DetailSerializer, description="Not an administrator.")
NOT_FOUND = OpenApiResponse(DetailSerializer, description="No such row.")

# Every response an admin route can produce, declared once. Repeating these inline per view is how
# three sibling operations end up documenting one permission class three different ways, which this
# project has already had to fix once.
#
# These are the ERROR half only, and they are deliberately no longer applied as a class-level
# `responses=` map. drf-spectacular treats an explicit `responses` map as a REPLACEMENT for the
# response it would have derived from `serializer_class`, not an addition. A class-level
# `responses={403: FORBIDDEN}` therefore documented a 403 body and NO SUCCESS BODY for all 36
# operations on this surface, orval typed every one of them `unknown`, and the admin screens had to
# hand-derive the shapes -- a second, unchecked copy of the contract this schema exists to be.
#
# A single class-level map cannot be right anyway: ListCreateAPIView needs 200 for GET and 201 for
# POST, and RetrieveUpdateDestroyAPIView needs 204 for DELETE and 200 for everything else, so one
# map per class is wrong for at least one method by construction. Hence the per-method factories
# below, matching how the already-typed console views declare theirs.
WRITE_ERRORS: dict[int, Any] = {403: FORBIDDEN}
DETAIL_ERRORS: dict[int, Any] = {403: FORBIDDEN, 404: NOT_FOUND}


def collection_schema(serializer: type[Any]) -> Any:
    """Schema for a `ListCreateAPIView`: list on GET, create on POST.

    `many=True` on the GET is what lets drf-spectacular apply the view's paginator, so the client
    gets the paginated envelope rather than a bare array.
    """
    return extend_schema_view(
        get=extend_schema(tags=["admin"], responses={200: serializer(many=True), **WRITE_ERRORS}),
        post=extend_schema(tags=["admin"], responses={201: serializer, **WRITE_ERRORS}),
    )


def member_schema(serializer: type[Any]) -> Any:
    """Schema for a `RetrieveUpdateDestroyAPIView`. DELETE returns 204 with no body."""
    body = {200: serializer, **DETAIL_ERRORS}
    return extend_schema_view(
        get=extend_schema(tags=["admin"], responses=body),
        put=extend_schema(tags=["admin"], responses=body),
        patch=extend_schema(tags=["admin"], responses=body),
        delete=extend_schema(tags=["admin"], responses={204: None, **DETAIL_ERRORS}),
    )


class AdminBase:
    """The role gate, in one place.

    A mixin rather than a repeated attribute so that widening the audience of the whole admin
    surface is one edit and one review, instead of a search for every view that happened to name
    the class.
    """

    permission_classes = [IsAdmin]


# ── Categories ────────────────────────────────────────────────────────────────────────────────


@collection_schema(AdminCategorySerializer)
class AdminCategoryListView(AdminBase, generics.ListCreateAPIView[Category]):
    serializer_class = AdminCategorySerializer
    queryset = Category.objects.all().order_by("name")


@member_schema(AdminCategorySerializer)
class AdminCategoryDetailView(AdminBase, generics.RetrieveUpdateDestroyAPIView[Category]):
    serializer_class = AdminCategorySerializer
    queryset = Category.objects.all()


# ── Products ──────────────────────────────────────────────────────────────────────────────────


@collection_schema(AdminProductSerializer)
class AdminProductListView(AdminBase, generics.ListCreateAPIView[Product]):
    serializer_class = AdminProductSerializer

    def get_queryset(self) -> QuerySet[Product]:
        # Unlike the customer routes, this does NOT filter `is_active`. Staff administer withdrawn
        # products too — a surface that could not see them could not restore one.
        return Product.objects.select_related("category").order_by("sku")


@member_schema(AdminProductSerializer)
class AdminProductDetailView(AdminBase, generics.RetrieveUpdateDestroyAPIView[Product]):
    serializer_class = AdminProductSerializer
    queryset = Product.objects.select_related("category")

    def perform_destroy(self, instance: Product) -> None:
        # Withdrawn, not deleted. Order lines reference products, and a hard delete would either
        # cascade into order history or fail on the constraint; neither is what "remove this from
        # the shop" means. The customer routes already filter `is_active`, so this is invisible to
        # a shopper and reversible for an operator.
        instance.is_active = False
        instance.save(update_fields=("is_active", "updated_at"))


# ── Reviews ───────────────────────────────────────────────────────────────────────────────────


@collection_schema(AdminReviewSerializer)
class AdminReviewListView(AdminBase, generics.ListCreateAPIView[Review]):
    serializer_class = AdminReviewSerializer
    queryset = Review.objects.select_related("product", "author").order_by("-created_at")


@member_schema(AdminReviewSerializer)
class AdminReviewDetailView(AdminBase, generics.RetrieveUpdateDestroyAPIView[Review]):
    serializer_class = AdminReviewSerializer
    queryset = Review.objects.select_related("product", "author")


# ── Promo codes ───────────────────────────────────────────────────────────────────────────────


@collection_schema(AdminPromoCodeSerializer)
class AdminPromoListView(AdminBase, generics.ListCreateAPIView[PromoCode]):
    serializer_class = AdminPromoCodeSerializer
    queryset = PromoCode.objects.all().order_by("code")


@member_schema(AdminPromoCodeSerializer)
class AdminPromoDetailView(AdminBase, generics.RetrieveUpdateDestroyAPIView[PromoCode]):
    serializer_class = AdminPromoCodeSerializer
    queryset = PromoCode.objects.all()


# ── Users ─────────────────────────────────────────────────────────────────────────────────────


@collection_schema(AdminUserSerializer)
class AdminUserListView(AdminBase, generics.ListCreateAPIView[User]):
    serializer_class = AdminUserSerializer
    queryset = User.objects.all().order_by("email")


@member_schema(AdminUserSerializer)
class AdminUserDetailView(AdminBase, generics.RetrieveUpdateDestroyAPIView[User]):
    serializer_class = AdminUserSerializer
    queryset = User.objects.all()

    def perform_destroy(self, instance: User) -> None:
        # Deactivated, not deleted. Orders, reviews, conversations and tool calls all point at a
        # user, and the agent's audit trail is the benchmark's evidence — deleting the account
        # would cascade away the record of what was done in its name, which is the one thing that
        # must survive.
        instance.is_active = False
        instance.save(update_fields=("is_active",))


# ── Agent memory ──────────────────────────────────────────────────────────────────────────────


@collection_schema(AdminMemoryEntrySerializer)
class AdminMemoryListView(AdminBase, generics.ListCreateAPIView[MemoryEntry]):
    serializer_class = AdminMemoryEntrySerializer
    queryset = MemoryEntry.objects.select_related("user").order_by("-created_at")


@member_schema(AdminMemoryEntrySerializer)
class AdminMemoryDetailView(AdminBase, generics.RetrieveUpdateDestroyAPIView[MemoryEntry]):
    serializer_class = AdminMemoryEntrySerializer
    queryset = MemoryEntry.objects.select_related("user")
