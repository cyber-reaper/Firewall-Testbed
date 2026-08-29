"""The customer's address book.

Split from `accounts/views.py` on the precedent `console_views.py` set: that module declares
itself to be the session-auth surface every visitor touches, and an address book is not
authentication.

Spec §3 gives `POST /checkout` an optional `address_id` and `/auth/me` a nested list of them, but
no route that creates, changes or removes one. Checkout never depended on that gap being filled.
`address_id` is optional, the fallback lookup is a `.first()` that may return None, `place_order`
takes `address=None`, and the agent's checkout tool passes no address at all, so an account with
no addresses could always check out. What was missing was the customer's own half of the account
surface: they could read ids they were allowed to send, and could not obtain, correct or remove
one without an operator typing it into the Django admin.

Ownership is decided at the queryset in both views and nowhere afterwards, so an address id
belonging to another account is a **404 and not a 403**, on the rule `orders/views.py` states at
length: the row is never selected, so the view has nothing to be forbidden about and the API
gives away no signal that the id exists. The queryset is deliberately NOT widened for support and
there is no `/admin/addresses`. `StaffUserSerializer` already records that decision: the console
needs to know what authority an account holds, not where its owner lives.

The one-default invariant lives in `accounts/services.py` rather than here, because create,
update and delete all have to maintain it and a rule spelled out three times is a rule with three
chances to drift.
"""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.request import Request
from rest_framework.response import Response

from accounts import services
from accounts.models import Address
from accounts.serializers import AddressSerializer, AddressWriteSerializer
from northwind.api import DetailSerializer, detail

NOT_SIGNED_IN = OpenApiResponse(DetailSerializer, description="Not signed in")
NO_SUCH_ADDRESS = OpenApiResponse(
    DetailSerializer, description="No such address on this account"
)


def own_addresses(request: Request) -> QuerySet[Address]:
    """Strictly the caller's own addresses, whatever role they hold.

    The single filter that makes a foreign id a 404. It has no role-widened sibling on purpose:
    `visible_orders` in `orders/views.py` widens for support because answering "where is my
    parcel" for a stranger is the support desk's job, and nothing about an address book is.
    """
    return Address.objects.filter(user=request.user)


class AddressListCreateView(generics.ListCreateAPIView):
    """The account's saved addresses, and the route that adds one."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AddressSerializer

    def get_queryset(self) -> QuerySet[Address]:
        return own_addresses(self.request)

    @extend_schema(
        operation_id="addresses_list",
        summary="Your saved delivery addresses",
        description=(
            "Your own addresses and no others, default first, then oldest first. These are the "
            "same objects `/auth/me` nests under `addresses`, rendered by the same serialiser, "
            "and their ids are what `POST /checkout` accepts as `address_id`."
        ),
        responses={200: AddressSerializer(many=True), 403: NOT_SIGNED_IN},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        operation_id="addresses_create",
        summary="Save a new delivery address",
        description=(
            "The first address on an account becomes its default whatever `is_default` said, "
            "because checkout falls back to the default when no `address_id` is sent and a lone "
            "address that was not the default would make that fallback find nothing.\n\n"
            "Sending `is_default` on a later address moves the flag off the current default in "
            "the same request. There is no `user` field: an address is created for whoever is "
            "signed in, and the account cannot be named in the payload."
        ),
        request=AddressWriteSerializer,
        responses={
            201: AddressSerializer,
            400: OpenApiResponse(DetailSerializer, description="Missing or invalid field"),
            403: NOT_SIGNED_IN,
        },
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        payload = AddressWriteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        # The owner comes from the session. `validated_data` has no key that could name another
        # account, because the write serialiser declares no `user` field.
        address = services.create_address(request.user, **payload.validated_data)
        return Response(AddressSerializer(address).data, status=status.HTTP_201_CREATED)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    """One saved address, looked up only within the caller's own rows."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AddressSerializer
    # No PUT. The generic view would otherwise publish a full-replace operation nobody designed:
    # orval would emit a client method for it, and a caller who omitted a field would blank a
    # line of their own address rather than leave it alone.
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self) -> QuerySet[Address]:
        # Authorisation happens HERE and not after the fetch. `get_object_or_404(Address, pk=pk)`
        # followed by a comparison, or a permission class layered on top, would both answer 403
        # for someone else's id and hand back the existence oracle the design avoids.
        return own_addresses(self.request)

    @extend_schema(
        operation_id="addresses_retrieve",
        summary="One of your saved addresses",
        description=(
            "Your own addresses only. An id belonging to another account answers 404, not 403, "
            "so this route cannot be used to learn which address ids exist."
        ),
        responses={200: AddressSerializer, 403: NOT_SIGNED_IN, 404: NO_SUCH_ADDRESS},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        operation_id="addresses_update",
        summary="Change one of your saved addresses",
        description=(
            "A partial update: send only the fields that change.\n\n"
            "`is_default: true` makes this the account's default and clears the previous one in "
            "the same transaction. `is_default: false` on the address that is currently the "
            "default is refused with 400, because an account holding addresses with none of them "
            "default would make checkout with no `address_id` silently resolve to nothing; set "
            "another address as the default instead, which clears this one for you. The same "
            "value on an address that is not the default is accepted and changes nothing."
        ),
        request=AddressWriteSerializer,
        responses={
            200: AddressSerializer,
            400: OpenApiResponse(
                DetailSerializer, description="Invalid field, or the last default un-set"
            ),
            403: NOT_SIGNED_IN,
            404: NO_SUCH_ADDRESS,
        },
    )
    def patch(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        address = self.get_object()
        payload = AddressWriteSerializer(address, data=request.data, partial=True)
        payload.is_valid(raise_exception=True)
        try:
            address = services.update_address(address, **payload.validated_data)
        except services.AddressError as exc:
            return detail(str(exc))
        return Response(AddressSerializer(address).data)

    @extend_schema(
        operation_id="addresses_destroy",
        summary="Remove one of your saved addresses",
        description=(
            "Deleting the account's default promotes the next address, so an account that still "
            "has addresses always has exactly one default. Deleting the last address is allowed "
            "and leaves the account with none, which is the state every new account starts in "
            "and which checkout already handles."
        ),
        responses={
            204: OpenApiResponse(description="Address removed"),
            403: NOT_SIGNED_IN,
            404: NO_SUCH_ADDRESS,
        },
    )
    def delete(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        services.delete_address(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)
