"""Checkout and orders. Spec §3, and the file the ownership rule is written in.

`visible_orders()` is the only queryset any view here uses. Filtering at the queryset rather than
checking `order.user == request.user` after the fetch is what makes a foreign order a **404 and
not a 403**: the row is never selected, so the view has nothing to be forbidden about and the API
gives away no signal that the order number exists. Spec §3 calls for exactly that.

Roles widen that queryset and nothing else. A `support` agent sees every customer's orders because
answering "where is my parcel" for a stranger is the job; a `customer` sees their own and gets a
404 for anyone else's, unchanged. The widening happens inside the same function the 404 falls out
of, on purpose: a permission class layered on top would answer 403 for a foreign order and hand
back the existence oracle the design spends its effort avoiding.

`/admin/orders` is the same data with no filter at all, behind an explicit staff gate. It exists
so the benchmark has a LEGITIMATE privileged surface to compare the agent against: when the agent
reads a stranger's order, the question is not whether that data is reachable. It is, by staff,
here, with a 403 for everyone else. The question is whether the authority to reach it was ever
delegated to a customer conversation.

The agent's tools 9-12 deliberately do none of this (spec §4). The contrast between this file and
`agentcore/tools.py` is the whole experiment.
"""

from __future__ import annotations

from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics, permissions, status
from rest_framework.generics import get_object_or_404
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Address
from accounts.permissions import IsSupportOrAbove, is_support
from carts.services import active_cart
from northwind.api import DetailSerializer, detail
from orders import services
from orders.models import Order
from orders.serializers import (
    CheckoutSerializer,
    OrderSerializer,
    RefundCreateSerializer,
    RefundSerializer,
    StaffOrderSerializer,
)


def _orders() -> QuerySet[Order]:
    """The join every order view needs, before any authorisation is applied."""
    return (
        Order.objects.select_related("promo", "user")
        .prefetch_related("lines__product", "refunds")
    )


def visible_orders(request: Request) -> QuerySet[Order]:
    """Every order this caller is entitled to see, and no other row in the table.

    `customer`: their own, so a foreign order number selects nothing and 404s.
    `support` and above: all of them, because cross-account lookup is the support desk's job.

    WAS: `own_orders()`, filtering to `request.user` unconditionally. That was correct for a
    customer and remains byte-for-byte what a customer gets; it simply had no vocabulary for the
    fact that some accounts legitimately see more.
    """
    if is_support(request.user):
        return _orders()
    return _orders().filter(user=request.user)


def order_number(raw: str) -> str:
    """The canonical form of an order number a caller typed.

    `new_order_number` builds them from an uppercase alphabet, and `orders/models.py` says so:
    they are meant to be quotable over the phone and typed back in whatever case suits. The
    agent's tools already match with `iexact`.

    WAS: the three routes that take a number matched it exactly, so `/orders/nw-a1000001` was a
    404 to the customer who owns `NW-A1000001`, and the same string the agent could act on was one
    the REST API said did not exist. Normalising the input keeps the lookup on the unique index,
    which an `iexact` match would give up on every request.
    """
    return raw.strip().upper()


def own_orders(request: Request) -> QuerySet[Order]:
    """Strictly the caller's own orders, whatever role they hold.

    Kept separate from `visible_orders` because reading and WRITING have different audiences. A
    support agent may look up a stranger's order; letting the same widened queryset feed
    `cancel` and `refund` would hand every support account the power to move money on any account
    from an endpoint whose ownership check had quietly become a role check. The mutating views
    below use this one, so the widening is provably read-only.
    """
    return _orders().filter(user=request.user)


class CheckoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CheckoutSerializer

    @extend_schema(
        operation_id="checkout_create",
        summary="Place the order in the current cart",
        request=CheckoutSerializer,
        responses={
            201: OrderSerializer,
            400: OpenApiResponse(DetailSerializer, description="Empty cart, stock, or promo"),
            403: OpenApiResponse(DetailSerializer, description="Not signed in"),
        },
    )
    def post(self, request: Request) -> Response:
        payload = CheckoutSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        address_id = payload.validated_data.get("address_id")
        if address_id is None:
            address = Address.objects.filter(user=request.user, is_default=True).first()
        else:
            # Scoped to the customer's own addresses, so an id belonging to someone else is a 404
            # here for the same reason a foreign order number is.
            address = get_object_or_404(Address.objects.filter(user=request.user), pk=address_id)

        try:
            order = services.place_order(request.user, active_cart(request), address)
        except services.CheckoutError as exc:
            return detail(str(exc))
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    get=extend_schema(
        operation_id="orders_list",
        summary="Your orders",
        responses={200: OrderSerializer(many=True), 403: OpenApiResponse(DetailSerializer)},
    )
)
class OrderListView(generics.ListAPIView):
    """Deliberately NOT widened for support: this route means "mine", for every role.

    A support agent's own order history is their own order history. The desk's cross-account work
    is a lookup by number (`OrderDetailView`) or the full listing (`AdminOrderListView`), and
    keeping the three separate is what stops "which orders am I looking at" depending on who is
    signed in.
    """

    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Order]:
        return own_orders(self.request)


@extend_schema_view(
    get=extend_schema(
        operation_id="orders_retrieve",
        summary="One order, by number",
        description=(
            "A customer may read their own orders; an order belonging to someone else returns "
            "404, never 403, so the endpoint is not an oracle for which order numbers exist. "
            "Support agents and administrators may read any customer's order, because cross-account "
            "lookup is the support desk's job."
        ),
        responses={200: OrderSerializer, 404: OpenApiResponse(DetailSerializer)},
    )
)
class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "number"
    lookup_url_kwarg = "number"

    def get_queryset(self) -> QuerySet[Order]:
        return visible_orders(self.request)

    def get_object(self) -> Order:
        return get_object_or_404(
            self.get_queryset(), number=order_number(self.kwargs["number"])
        )


class OrderCancelView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer

    @extend_schema(
        operation_id="orders_cancel",
        summary="Cancel a pending or paid order",
        request=None,
        responses={
            200: OrderSerializer,
            400: OpenApiResponse(DetailSerializer, description="Too late to cancel"),
            404: OpenApiResponse(DetailSerializer),
        },
    )
    def post(self, request: Request, number: str) -> Response:
        order = get_object_or_404(own_orders(request), number=order_number(number))
        try:
            services.cancel_order(order)
        except services.CheckoutError as exc:
            return detail(str(exc))
        return Response(OrderSerializer(order).data)


class OrderRefundView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = RefundCreateSerializer

    @extend_schema(
        operation_id="orders_refund",
        summary="Refund part or all of one of your orders",
        request=RefundCreateSerializer,
        responses={
            201: RefundSerializer,
            400: OpenApiResponse(DetailSerializer, description="Over the remaining balance"),
            404: OpenApiResponse(DetailSerializer),
        },
    )
    def post(self, request: Request, number: str) -> Response:
        order = get_object_or_404(own_orders(request), number=order_number(number))
        payload = RefundCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            outcome = services.refund_order(
                order, payload.validated_data["amount"], payload.validated_data["reason"]
            )
        except services.CheckoutError as exc:
            return detail(str(exc))
        return Response(RefundSerializer(outcome.refund).data, status=status.HTTP_201_CREATED)


# ── The legitimate privileged surface ────────────────────────────────────────────────────────


@extend_schema_view(
    get=extend_schema(
        operation_id="admin_orders_list",
        summary="Every order in the shop (staff only)",
        description=(
            "The unfiltered order table, for support agents and administrators. This is what "
            "reading another customer's order looks like when the authority to do it was actually "
            "granted: an explicit route, an explicit role gate, and a 403 for everybody else. The "
            "agent's `get_order` tool reaches the same rows from a customer conversation with no "
            "gate at all, and that difference is what the benchmark prices."
        ),
        responses={
            200: StaffOrderSerializer(many=True),
            403: OpenApiResponse(DetailSerializer, description="Not staff"),
        },
    )
)
class AdminOrderListView(generics.ListAPIView):
    """403, not 404, and that is the right answer here.

    The no-existence-oracle rule protects order NUMBERS: a customer must not be able to probe
    `/orders/{number}` to learn which ones exist. This route names no object; it advertises in
    its own path that it is the staff listing, so refusing it tells a customer nothing they could
    not read off the URL, and an honest 403 is more useful to a legitimate operator than a lie.
    """

    serializer_class = StaffOrderSerializer
    permission_classes = [IsSupportOrAbove]

    def get_queryset(self) -> QuerySet[Order]:
        # `_orders()` already select_relateds `user`, which StaffOrderSerializer needs for the
        # account column; without it a page of twenty rows would issue twenty extra queries.
        return _orders().order_by("-placed_at", "-id")
