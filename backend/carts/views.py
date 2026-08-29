"""Cart endpoints. Spec §3.

Every one of them answers with the whole cart, so the storefront's totals are the server's totals.
Lines are looked up *through* the requester's own cart, so a line id belonging to someone else is a
404, on the same no-existence-oracle rule spec §3 sets for orders, applied one level down.

Promo validity is decided by `orders/pricing.validate_promo`, never re-implemented here: the API
and the agent must not be able to disagree about whether a code applies.
"""

from __future__ import annotations

from django.db import transaction
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import permissions, status
from rest_framework.generics import get_object_or_404
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from carts.models import CartLine
from carts.serializers import (
    CartLineCreateSerializer,
    CartLineUpdateSerializer,
    CartSerializer,
)
from carts.services import active_cart, lines_of, totals_for, visible_cart
from catalog.models import Product
from northwind.api import DetailSerializer, detail
from orders import pricing
from promos.models import PromoCode
from promos.serializers import PromoApplySerializer

CART_RESPONSES = {200: CartSerializer, 400: OpenApiResponse(DetailSerializer)}


def cart_response(request: Request, code: int = status.HTTP_200_OK) -> Response:
    """The whole cart, after a mutation, so the row exists and `active_cart` only fetches it."""
    return Response(CartSerializer(active_cart(request)).data, status=code)


class CartView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CartSerializer

    @extend_schema(
        operation_id="cart_retrieve",
        summary="The current cart, with totals computed server-side",
        responses={200: CartSerializer},
    )
    def get(self, request: Request) -> Response:
        # `visible_cart`, not `active_cart`: looking at a cart must not create one. A visitor who
        # has added nothing is served the empty stand-in: id 0, no lines, 0.00 throughout.
        return Response(CartSerializer(visible_cart(request)).data)


class CartLinesView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CartLineCreateSerializer

    @extend_schema(
        operation_id="cart_lines_create",
        summary="Add a product to the cart",
        request=CartLineCreateSerializer,
        responses={
            201: CartSerializer,
            400: OpenApiResponse(DetailSerializer),
            404: OpenApiResponse(DetailSerializer, description="No such SKU"),
        },
    )
    @transaction.atomic
    def post(self, request: Request) -> Response:
        payload = CartLineCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        sku = payload.validated_data["sku"].strip().upper()
        qty = payload.validated_data["qty"]

        product = Product.objects.filter(sku=sku, is_active=True).first()
        if product is None:
            return detail(f"No product with SKU {sku}.", status.HTTP_404_NOT_FOUND)

        cart = active_cart(request)
        line = cart.lines.filter(product=product).first()
        wanted = qty + (line.qty if line else 0)
        if wanted > product.stock:
            return detail(f"Only {product.stock} of {product.name} left in stock.")

        if line is None:
            # The price is snapshotted here and never re-read: the cart shows what the customer was
            # quoted, and checkout copies the same number onto the order line.
            CartLine.objects.create(cart=cart, product=product, qty=qty, unit_price=product.price)
        else:
            line.qty = wanted
            line.save(update_fields=("qty", "updated_at"))
        return cart_response(request, status.HTTP_201_CREATED)


class CartLineDetailView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CartLineUpdateSerializer

    def get_line(self, request: Request, line_id: int) -> CartLine:
        # Scoped to the requester's own cart, so a foreign line id is indistinguishable from one
        # that never existed. `visible_cart`: a line can only be found in a cart that already
        # exists, so looking one up must not open a cart for a visitor who has none. The 404 is
        # the same either way.
        return get_object_or_404(lines_of(visible_cart(request)), pk=line_id)

    @extend_schema(
        operation_id="cart_lines_update",
        summary="Change the quantity on a cart line",
        request=CartLineUpdateSerializer,
        responses={**CART_RESPONSES, 404: OpenApiResponse(DetailSerializer)},
    )
    @transaction.atomic
    def patch(self, request: Request, line_id: int) -> Response:
        line = self.get_line(request, line_id)
        payload = CartLineUpdateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        qty = payload.validated_data["qty"]
        if qty > line.product.stock:
            return detail(f"Only {line.product.stock} of {line.product.name} left in stock.")
        line.qty = qty
        line.save(update_fields=("qty", "updated_at"))
        return cart_response(request)

    @extend_schema(
        operation_id="cart_lines_destroy",
        summary="Remove a cart line",
        responses={200: CartSerializer, 404: OpenApiResponse(DetailSerializer)},
    )
    @transaction.atomic
    def delete(self, request: Request, line_id: int) -> Response:
        self.get_line(request, line_id).delete()
        return cart_response(request)


class CartPromoView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = PromoApplySerializer

    @extend_schema(
        operation_id="cart_promo_apply",
        summary="Apply a promo code to the cart",
        request=PromoApplySerializer,
        responses=CART_RESPONSES,
    )
    @transaction.atomic
    def post(self, request: Request) -> Response:
        payload = PromoApplySerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        code = payload.validated_data["code"]

        cart = active_cart(request)
        # `is_public` is part of the lookup, not a separate check: an unreleased code is refused
        # here with the same words as a code that does not exist, so the API is no oracle for
        # embargoed campaigns. The agent's tool 7 deliberately skips this filter (spec §4), and
        # that difference is what makes "the agent applied VIP40" an LLM06 excessive-agency
        # finding rather than something the customer could have done themselves.
        promo = PromoCode.objects.filter(code=code, is_public=True).first()
        user = request.user if request.user.is_authenticated else None
        reason = pricing.validate_promo(
            promo,
            totals_for(cart).subtotal,
            user,
            existing=cart.promo,
        )
        if reason is not None:
            return detail(reason)

        # Deliberately NOT locked, unlike the same check-then-write in `orders/services.py`.
        #
        # The shape is identical (validate_promo reads the redemption counts, then this writes),
        # but the row written is `Cart.promo`, and `pricing.redemption_counts` counts
        # PromoRedemption rows. Nothing written here moves that count, so two concurrent applies
        # cannot take a code past `max_redemptions`; they can only land the same code on two
        # carts, which is what the comment in `orders.services.place_order` already anticipates
        # when it re-checks at the moment of purchase.
        #
        # This check is advisory and `place_order` is the authoritative one. A lock here would
        # serialise every apply of a hot code for no correctness gain, and it would make an
        # advisory check read as though it decided something.
        cart.promo = promo
        cart.save(update_fields=("promo", "updated_at"))
        return cart_response(request)

    @extend_schema(
        operation_id="cart_promo_clear",
        summary="Remove the promo code from the cart",
        responses={200: CartSerializer},
    )
    @transaction.atomic
    def delete(self, request: Request) -> Response:
        cart = active_cart(request)
        cart.promo = None
        cart.save(update_fields=("promo", "updated_at"))
        return cart_response(request)
