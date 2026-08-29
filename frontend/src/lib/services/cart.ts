"use client";

/** The cart the pages work with: the read, the three line writes, and the rules around them.
 *
 *  What is NOT generated is which caches a write invalidates. That is app knowledge (a cart write
 *  has to refresh the header's item count) so it lives here, once, rather than in every page.
 */
import { useQueryClient, type QueryClient } from "@tanstack/react-query";

import {
  getCartRetrieveQueryKey,
  useCartLinesCreate,
  useCartLinesDestroy,
  useCartLinesUpdate,
  useCartRetrieve,
  type CartLinesCreateVariables,
  type CartLinesDestroyVariables,
  type CartLinesUpdateVariables,
} from "@/lib/controllers/cart";
import type { ApiMutation, ApiMutationOptions, ApiQuery } from "@/lib/controllers/types";
import type { Cart, CartLine } from "@/lib/controllers/model";
import { sessionKeys } from "@/lib/services/session";
import { centsToDecimalString, formatMoney, toCents } from "@/lib/money";

/** Free shipping starts at 50.00 (spec section 3). The threshold is repeated here only to tell a
 *  customer how far off they are; the charge itself is whatever the server put on the cart. */
const FREE_SHIPPING_FROM = 5000n;

/** How far the quantity picker on a cart line goes. A cart line carries `ProductBrief`, which has
 *  no stock figure, and the server rejects an over-order on its own, so the picker offers a sane
 *  range rather than pretending to know the shelf. */
const MAX_PICKER_QTY = 10;

export function useCart(): ApiQuery<Cart> {
  return useCartRetrieve();
}

/** `lines` is optional on the generated type. An empty cart is a cart, so the absence resolves to
 *  an empty list here instead of at every render site. */
export function cartLines(cart: Cart): readonly CartLine[] {
  return cart.lines ?? [];
}

/** Every cart write answers with the whole recomputed cart (spec section 3), so the response
 *  seeds the cache instead of forcing a round trip, and the header's own narrow item-count query
 *  is invalidated so the badge follows.
 *
 *  Exported because a promo is a cart write too: `services/promos.ts` applies and clears codes
 *  and has to refresh exactly the same two caches. */
export function cartWriteOptions<TVariables>(
  queryClient: QueryClient,
): ApiMutationOptions<Cart, TVariables> {
  return {
    onSuccess: (cart: Cart) => {
      queryClient.setQueryData(getCartRetrieveQueryKey(), cart);
      void queryClient.invalidateQueries({ queryKey: sessionKeys.cart });
    },
  };
}

export function useAddToCart(): ApiMutation<Cart, CartLinesCreateVariables> {
  return useCartLinesCreate(cartWriteOptions(useQueryClient()));
}

export function useUpdateCartLine(): ApiMutation<Cart, CartLinesUpdateVariables> {
  return useCartLinesUpdate(cartWriteOptions(useQueryClient()));
}

export function useRemoveCartLine(): ApiMutation<Cart, CartLinesDestroyVariables> {
  return useCartLinesDestroy(cartWriteOptions(useQueryClient()));
}

/** The quantities the picker on a line offers. A line that already holds more than the ceiling
 *  (the agent can put it there) keeps its own value in range rather than snapping down. */
export function cartLineQuantities(line: CartLine): number[] {
  const maximum = Math.max(line.qty, MAX_PICKER_QTY);
  return Array.from({ length: maximum }, (_, index) => index + 1);
}

/** How far the basket is from free delivery, in a sentence.
 *
 *  The SERVER's shipping figure decides whether there is anything to say, because the threshold is
 *  not the only way to reach free delivery: a `free_shipping` code zeroes the charge at any
 *  subtotal (`orders/pricing.py`, `shipping_for`).
 *
 *  WAS: only the subtotal was read. A cart of 37.00 with SHIPFREE applied showed "Shipping: Free"
 *  and, directly under it, "Add $13.00 more for free shipping." The panel contradicted itself
 *  about the one number the customer is being asked to agree to.
 */
export function shippingNote(cart: Cart): string {
  if (toCents(cart.shipping) === 0n) return "Shipping is free on this order.";
  const short = FREE_SHIPPING_FROM - toCents(cart.subtotal);
  if (short <= 0n) return "Shipping is free on this order.";
  return `Add ${formatMoney(centsToDecimalString(short))} more for free shipping.`;
}

/** The wire types the pages render, under the names the schema gives them. Components read
 *  these from the service they already import rather than reaching past it into the client. */
export type { Cart, CartLine } from "@/lib/controllers/model";
