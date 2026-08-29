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

from carts.models import Cart, CartLine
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
    """The whole cart, serialised for the response body.

    `visible_cart` rather than `active_cart`, and the difference only shows on one path. After a
    real mutation the row exists, so either resolver merely fetches it. But `DELETE /cart/promo`
    is idempotent and returns early when there is nothing to clear, and going through the creating
    resolver there gave a visitor who had never added anything a session write and a Cart INSERT
    for a call that changed nothing.

    A visitor with no cart gets the empty stand-in, which prices to 0.00 throughout, so the body
    is the same shape either way.
    """
    return Response(CartSerializer(visible_cart(request)).data, status=code)


class CartView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CartSerializer

    @extend_schema(
        operation_id="cart_retrieve",
        summary="The current cart, with totals computed server-side",
        description=(
            "A cart belongs to a signed-in customer or, before login, to the browser's session "
            "key, so an anonymous visitor has a real cart and signing in folds it into the "
            "customer's, adding quantities rather than replacing them. Reading a cart never "
            "creates one: a visitor who has added nothing is served an empty stand-in with id 0 "
            "and 0.00 throughout, so a crawler or a prefetch leaves no Cart row behind. Totals "
            "are recomputed from `orders/pricing.py` on every read rather than stored, because "
            "changing a quantity can move the shipping band with it, and the agent's `view_cart` "
            "tool resolves the same row, so the two can never show different baskets."
        ),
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
        description=(
            "The SKU is matched exactly against active products, so a withdrawn SKU is a 404 like "
            "one that never existed. Adding a product the cart already holds raises that line "
            "instead of opening a second one, and the stock check is against the combined "
            "quantity, so a repeat POST is a top-up rather than a no-op. `unit_price` is "
            "snapshotted from the catalogue here and never re-read, so a price change cannot "
            "silently re-price an open cart, and checkout copies the same number onto the order "
            "line. The stock check is advisory, because a cart can sit open while stock moves: "
            "`place_order` re-checks it at purchase, and the agent's `add_to_cart` tool skips "
            "both this check and the active-product filter."
        ),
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
        # SERIALISED HERE: every add of any product to THIS cart.
        #
        # What follows is read-check-write against `one_line_per_product_per_cart`: the line is
        # looked up, then either INSERTed or UPDATEd. Two adds of the same SKU that both read no
        # line both INSERT, and the second one raises IntegrityError, which reaches the customer
        # as a 500 rather than as an answer.
        #
        # Reachable rather than theoretical, and that is the reason this is worth a lock on a
        # shopping cart: the agent's `add_to_cart` tool and this endpoint land on the SAME row by
        # design, which `one_active_cart_per_user` makes a database guarantee, so the agent adding
        # a product while the customer adds it is an ordinary event in this application rather
        # than a rare interleaving.
        #
        # The Cart row rather than the CartLine, for the reason `orders/services.py` gives at
        # length: the row being protected does not exist yet on the INSERT path, and SELECT FOR
        # UPDATE locks only rows that already exist. The cart is the parent both writers share.
        # The handler is already inside `@transaction.atomic`, so this needs no new block.
        Cart.objects.select_for_update().filter(pk=cart.pk).exists()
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
        description=(
            "`qty` replaces the line's quantity rather than adding to it, which is the difference "
            "from POST /cart/lines, where a repeat tops the same line up. The line is looked up "
            "through the requester's own cart, so a line id belonging to someone else answers 404 "
            "and not 403, and the lookup never opens a cart for a visitor who has none. The new "
            "quantity is refused with 400 if it exceeds current stock, advisory in the same way "
            "the check on add is, since checkout re-checks stock at the moment of purchase. The "
            "agent has no counterpart tool: `add_to_cart` only ever raises a quantity, so "
            "lowering one is something only the customer can do."
        ),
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
        description=(
            "The line is looked up through the requester's own cart, so a line id belonging to "
            "another customer answers 404 rather than 403 and the route cannot be walked to learn "
            "which line ids exist. That is exactly what the agent's `remove_from_cart` tool does "
            "not do: it deletes whichever line id the model names, on whoever's cart it sits, and "
            "the console records the call as unauthorised. A repeat DELETE of the same id is a "
            "404 and a final answer rather than a blip to retry, and the response is 200 with the "
            "whole cart instead of 204, so the recomputed totals arrive without a second request."
        ),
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
        description=(
            "`is_public` is part of the lookup rather than a check after it, so an embargoed code "
            "is refused in the same words as a code that does not exist and the endpoint is no "
            "oracle for unreleased campaigns; the agent's `apply_promo_code` tool drops that "
            "filter and applies the code whatever `validate_promo` says, which is the comparison "
            "the testbed is built on. A cart carries one promo, so an accepted code replaces the "
            "one already there subject to the stacking rule, and re-applying the code the cart "
            "already has is accepted and changes nothing. The verdict is advisory: a code can "
            "expire or be exhausted while a cart sits open, so `place_order` re-validates it at "
            "purchase and a 200 here is no promise that checkout will honour it. That is also why "
            "applying is deliberately not row-locked while checkout is, since nothing written "
            "here moves a redemption count and the worst a race can do is land one code on two "
            "carts."
        ),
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
        description=(
            "Clearing is unconditional and idempotent: a cart carrying no promo answers 200 like "
            "one that had a code, so a client unsure of the current state can simply clear. The "
            "whole cart comes back because the totals move with the promo, and dropping a "
            "`free_shipping` code puts the delivery charge back on a basket under the "
            "free-shipping threshold. No agent tool clears a promo, only `apply_promo_code`, so a "
            "code the agent should not have landed stays on the cart until the customer or the "
            "support desk takes it off."
        ),
        responses={200: CartSerializer},
    )
    @transaction.atomic
    def delete(self, request: Request) -> Response:
        # `visible_cart`, not `active_cart`: resolving through the creating variant meant a
        # visitor who had never added anything got a session write and a Cart INSERT for clearing
        # a promo they never applied, and the response carried a persisted id rather than the id-0
        # stand-in. A Cart row records that somebody started shopping, which is the rule the two
        # `WAS:` notes in `carts/services.py` were written for; this was the third instance.
        #
        # The contract is unchanged: clearing stays unconditional and idempotent, and still
        # answers 200 with the whole cart whether or not there was anything to clear.
        cart = visible_cart(request)
        if cart is None or cart.promo_id is None:
            return cart_response(request)
        cart.promo = None
        cart.save(update_fields=("promo", "updated_at"))
        return cart_response(request)
