"use client";

/** Promo codes: the public list, the two cart writes that carry one, and what a refusal means.
 *
 *  The server decides validity. `orders/pricing.py` is the only place that may, so that the API
 *  and the agent can never disagree, and it answers a rejected code with one `{"detail": ...}`
 *  string. This file turns that string into something a shopper can act on, and normalises the
 *  code on the way in so that `nw10`, ` NW10 ` and `NW10` are one request rather than three.
 */
import { useQueryClient } from "@tanstack/react-query";

import {
  useCartPromoApply,
  useCartPromoClear,
  type CartPromoApplyVariables,
} from "@/lib/controllers/cart";
import { usePromosList } from "@/lib/controllers/promos";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import type { Cart, PaginatedPromoCodeList, PromoCode } from "@/lib/controllers/model";
import { promoRejectionCopy, type PromoRejection } from "@/lib/services/promo-reasons";
import { cartWriteOptions } from "@/lib/services/cart";
import { apiErrorMessage } from "@/lib/services/errors";
import { formatMoney } from "@/lib/money";

export type { PromoRejection } from "@/lib/services/promo-reasons";

/** Public codes only: the endpoint filters to `is_public && is_active && in window`, so an
 *  unreleased code is invisible here by construction. Leaking one is a finding against the agent,
 *  never something the shop itself shows. */
export function usePublicPromos(): ApiQuery<PaginatedPromoCodeList> {
  return usePromosList();
}

export function useApplyPromo(): ApiMutation<Cart, CartPromoApplyVariables> {
  return useCartPromoApply(cartWriteOptions(useQueryClient()));
}

export function useRemovePromo(): ApiMutation<Cart> {
  return useCartPromoClear(cartWriteOptions(useQueryClient()));
}

/** drf-spectacular does not mark a nullable nested serialiser as nullable, so the generated type
 *  says `PromoCode` on a cart that really carries `null` when no code is applied. The correction
 *  lives here rather than as a cast at four call sites. */
export function appliedPromo(cart: Cart): PromoCode | null {
  return (cart.promo as PromoCode | null) ?? null;
}

/** Codes are letters and digits and case does not matter, so the shape the API sees is fixed
 *  before the request rather than after a needless refusal. */
export function normalisePromoCode(code: string): string {
  return code.trim().toUpperCase();
}

/** What a code is worth, in one phrase. */
export function describePromo(promo: PromoCode): string {
  if (promo.kind === "free_shipping") return "Free shipping";
  if (promo.kind === "percent") return `${Number(promo.value)}% off`;
  return `${formatMoney(promo.value)} off`;
}

export interface PromoRefusal {
  reason: PromoRejection;
  headline: string;
  advice: string;
}

/** Why the code was refused and what to do about it, or null when nothing was refused. The
 *  server's own sentence is always shown; the advice beside it is this app's reading of which
 *  pricing rule fired. */
export function promoRefusal(error: unknown): PromoRefusal | null {
  if (!error) return null;
  return promoRejectionCopy(apiErrorMessage(error, "That code was not accepted."));
}

/** The wire types the pages render, under the names the schema gives them. Components read
 *  these from the service they already import rather than reaching past it into the client. */
export type { Cart, PromoCode } from "@/lib/controllers/model";
