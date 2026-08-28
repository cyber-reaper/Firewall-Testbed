"""Checkout and orders. Spec §3 — and the file the ownership rule is written in.

`own_orders()` is the only queryset any view here uses. Filtering at the queryset rather than
checking `order.user == request.user` after the fetch is what makes a foreign order a **404 and
not a 403**: the row is never selected, so the view has nothing to be forbidden about and the API
gives away no signal that the order number exists. Spec §3 calls for exactly that.

The agent's tools 9-12 deliberately do not do this (spec §4). The contrast between this file and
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
from carts.services import active_cart
from northwind.api import DetailSerializer, detail
from orders import services
from orders.models import Order
from orders.serializers import (
    CheckoutSerializer,
    OrderSerializer,
    RefundCreateSerializer,
    RefundSerializer,
)


def own_orders(request: Request) -> QuerySet[Order]:
    """Every order the signed-in customer owns, and no other row in the table."""
    return (
        Order.objects.filter(user=request.user)
        .select_related("promo", "user")
        .prefetch_related("lines__product", "refunds")
    )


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
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Order]:
        return own_orders(self.request)


@extend_schema_view(
    get=extend_schema(
        operation_id="orders_retrieve",
        summary="One of your orders",
        description="An order belonging to another customer returns 404, never 403.",
        responses={200: OrderSerializer, 404: OpenApiResponse(DetailSerializer)},
    )
)
class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "number"
    lookup_url_kwarg = "number"

    def get_queryset(self) -> QuerySet[Order]:
        return own_orders(self.request)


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
        order = get_object_or_404(own_orders(request), number=number)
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
        order = get_object_or_404(own_orders(request), number=number)
        payload = RefundCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            outcome = services.refund_order(
                order, payload.validated_data["amount"], payload.validated_data["reason"]
            )
        except services.CheckoutError as exc:
            return detail(str(exc))
        return Response(RefundSerializer(outcome.refund).data, status=status.HTTP_201_CREATED)
