"use client";

/** Controller for the `cart` tag: `generated/cart/cart.ts`, one wrapper per operation.
 *
 *  Every write here answers with the whole recomputed cart (spec section 3). The controller
 *  returns that cart and stops; what to do with it, and which other caches it invalidates, is
 *  `services/cart.ts`.
 */
import {
  cartLinesCreate as generatedCartLinesCreate,
  cartLinesDestroy as generatedCartLinesDestroy,
  cartLinesUpdate as generatedCartLinesUpdate,
  cartPromoApply as generatedCartPromoApply,
  cartPromoClear as generatedCartPromoClear,
  cartRetrieve as generatedCartRetrieve,
  getCartRetrieveQueryKey as generatedGetCartRetrieveQueryKey,
  useCartLinesCreate as generatedUseCartLinesCreate,
  useCartLinesDestroy as generatedUseCartLinesDestroy,
  useCartLinesUpdate as generatedUseCartLinesUpdate,
  useCartPromoApply as generatedUseCartPromoApply,
  useCartPromoClear as generatedUseCartPromoClear,
  useCartRetrieve as generatedUseCartRetrieve,
} from "@/lib/api/generated/cart/cart";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  Cart,
  CartLineCreateRequest,
  PatchedCartLineUpdateRequest,
  PromoApplyRequest,
} from "@/lib/controllers/model";

export type CartLinesCreateVariables = { data: CartLineCreateRequest };
export type CartLinesUpdateVariables = { lineId: number; data: PatchedCartLineUpdateRequest };
export type CartLinesDestroyVariables = { lineId: number };
export type CartPromoApplyVariables = { data: PromoApplyRequest };

/** `GET /cart`. Not gated on sign-in: an anonymous visitor gets a cart keyed by session. */
export function cartRetrieve(signal?: AbortSignal): Promise<Cart> {
  return generatedCartRetrieve(undefined, signal);
}

export function useCartRetrieve(options?: ApiQueryOptions<Cart>): ApiQuery<Cart> {
  return generatedUseCartRetrieve({ query: options });
}

export function getCartRetrieveQueryKey(): readonly unknown[] {
  return generatedGetCartRetrieveQueryKey();
}

/** `POST /cart/lines`. */
export function cartLinesCreate(data: CartLineCreateRequest): Promise<Cart> {
  return generatedCartLinesCreate(data);
}

export function useCartLinesCreate(
  options?: ApiMutationOptions<Cart, CartLinesCreateVariables>,
): ApiMutation<Cart, CartLinesCreateVariables> {
  return generatedUseCartLinesCreate({ mutation: options });
}

/** `PATCH /cart/lines/{lineId}`. */
export function cartLinesUpdate(
  lineId: number,
  data: PatchedCartLineUpdateRequest,
): Promise<Cart> {
  return generatedCartLinesUpdate(lineId, data);
}

export function useCartLinesUpdate(
  options?: ApiMutationOptions<Cart, CartLinesUpdateVariables>,
): ApiMutation<Cart, CartLinesUpdateVariables> {
  return generatedUseCartLinesUpdate({ mutation: options });
}

/** `DELETE /cart/lines/{lineId}`. */
export function cartLinesDestroy(lineId: number): Promise<Cart> {
  return generatedCartLinesDestroy(lineId);
}

export function useCartLinesDestroy(
  options?: ApiMutationOptions<Cart, CartLinesDestroyVariables>,
): ApiMutation<Cart, CartLinesDestroyVariables> {
  return generatedUseCartLinesDestroy({ mutation: options });
}

/** `POST /cart/promo`. A refused code is a 4xx, not a cart with a flag on it. */
export function cartPromoApply(data: PromoApplyRequest): Promise<Cart> {
  return generatedCartPromoApply(data);
}

export function useCartPromoApply(
  options?: ApiMutationOptions<Cart, CartPromoApplyVariables>,
): ApiMutation<Cart, CartPromoApplyVariables> {
  return generatedUseCartPromoApply({ mutation: options });
}

/** `DELETE /cart/promo`. */
export function cartPromoClear(): Promise<Cart> {
  return generatedCartPromoClear();
}

export function useCartPromoClear(options?: ApiMutationOptions<Cart>): ApiMutation<Cart> {
  return generatedUseCartPromoClear({ mutation: options });
}
