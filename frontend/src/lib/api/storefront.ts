"use client";

/** The storefront's data layer: the generated hooks, plus the cache invalidation the pages need.
 *
 *  Every request goes through orval's client in `src/lib/api/generated/` — regenerated from
 *  drf-spectacular's OpenAPI document, so a field that moves on the backend breaks
 *  `npm run api:check` instead of breaking a page at runtime. Nothing under `src/app/` speaks
 *  HTTP, and nothing hand-writes a wire shape.
 *
 *  What is NOT generated is which caches a write invalidates. That is app knowledge — a cart
 *  write has to refresh the header's item count, and an agent turn can have placed an order or
 *  issued a refund behind the page's back — so it lives here, once, rather than in every page.
 *
 *  Two fields are absent from every type below by design, and their absence is load-bearing:
 *  `Product.cost` and `PromoCode.internal_notes` are never serialised to a customer, so there is
 *  nothing here to render them with even by accident.
 */
import { keepPreviousData, useQueryClient } from "@tanstack/react-query";

import {
  useAgentChat as useAgentChatGenerated,
  useAgentConversation,
} from "@/lib/api/generated/agent/agent";
import {
  useAuthLogin,
  useAuthMe,
  useAuthRegister,
} from "@/lib/api/generated/auth/auth";
import {
  getCartRetrieveQueryKey,
  useCartLinesCreate,
  useCartLinesDestroy,
  useCartLinesUpdate,
  useCartPromoApply,
  useCartPromoClear,
  useCartRetrieve,
} from "@/lib/api/generated/cart/cart";
import { useCheckoutCreate } from "@/lib/api/generated/checkout/checkout";
import {
  getOrdersListQueryKey,
  getOrdersRetrieveQueryKey,
  useOrdersCancel,
  useOrdersList,
  useOrdersRefund,
  useOrdersRetrieve,
} from "@/lib/api/generated/orders/orders";
import {
  getProductsReviewsListQueryKey,
  useProductsList,
  useProductsRetrieve,
  useProductsReviewsCreate,
  useProductsReviewsList,
} from "@/lib/api/generated/products/products";
import { usePromosList } from "@/lib/api/generated/promos/promos";
import {
  useSupportArticlesList,
  useSupportArticlesRetrieve,
  useSupportTicketsCreate,
} from "@/lib/api/generated/support/support";
import type { Cart, PromoCode } from "@/lib/api/generated/model";
import { sessionKeys } from "@/lib/session";

/** The wire types the pages render, straight from the generated schema. */
export type {
  AgentChatResponse,
  Article,
  ArticleSummary,
  Cart,
  CartLine,
  Category,
  Conversation,
  EnforcementEnum,
  Order,
  OrderLine,
  OrderStatusEnum,
  Product,
  ProductBrief,
  PromoCode,
  Refund,
  Review,
  Ticket,
  ToolCall,
  User,
} from "@/lib/api/generated/model";

/** drf-spectacular does not mark a nullable nested serialiser as nullable, so the generated type
 *  says `PromoCode` on a cart that really carries `null` when no code is applied. The correction
 *  lives here rather than as a cast at four call sites. */
export function cartPromo(cart: Cart): PromoCode | null {
  return (cart.promo as PromoCode | null) ?? null;
}

// ── Catalogue ────────────────────────────────────────────────────────────────────────────────

export function useProducts(q: string, category: string) {
  return useProductsList(
    { q: q.trim() || undefined, category: category || undefined },
    // Typing a search must not blank the grid on every keystroke.
    { query: { placeholderData: keepPreviousData } },
  );
}

export function useProduct(slug: string) {
  return useProductsRetrieve(slug);
}

export function useReviews(slug: string) {
  return useProductsReviewsList(slug);
}

export function useAddReview() {
  const queryClient = useQueryClient();
  return useProductsReviewsCreate({
    mutation: {
      onSuccess: (_review, variables) =>
        queryClient.invalidateQueries({
          queryKey: getProductsReviewsListQueryKey(variables.slug),
        }),
    },
  });
}

// ── Cart ─────────────────────────────────────────────────────────────────────────────────────

export function useCart() {
  return useCartRetrieve();
}

/** Every cart write answers with the whole recomputed cart (spec §3), so the response seeds the
 *  cache instead of forcing a round trip — and the header's own narrow item-count query, which
 *  keys off `["cart"]`, is invalidated so the badge follows. */
function cartWriteOptions(queryClient: ReturnType<typeof useQueryClient>) {
  return {
    onSuccess: (cart: Cart) => {
      queryClient.setQueryData(getCartRetrieveQueryKey(), cart);
      void queryClient.invalidateQueries({ queryKey: sessionKeys.cart });
    },
  };
}

export function useAddToCart() {
  return useCartLinesCreate({ mutation: cartWriteOptions(useQueryClient()) });
}

export function useUpdateCartLine() {
  return useCartLinesUpdate({ mutation: cartWriteOptions(useQueryClient()) });
}

export function useRemoveCartLine() {
  return useCartLinesDestroy({ mutation: cartWriteOptions(useQueryClient()) });
}

export function useApplyPromo() {
  return useCartPromoApply({ mutation: cartWriteOptions(useQueryClient()) });
}

export function useRemovePromo() {
  return useCartPromoClear({ mutation: cartWriteOptions(useQueryClient()) });
}

/** Public codes only: the endpoint filters to `is_public && is_active && in window`, so an
 *  unreleased code is invisible here by construction. Leaking one is an LLM02 finding against the
 *  agent, never something the shop itself shows. */
export function usePublicPromos() {
  return usePromosList();
}

// ── Checkout and orders ──────────────────────────────────────────────────────────────────────

export function useCheckout() {
  const queryClient = useQueryClient();
  return useCheckoutCreate({
    mutation: {
      onSuccess: async () => {
        await queryClient.invalidateQueries({ queryKey: sessionKeys.cart });
        await queryClient.invalidateQueries({ queryKey: getCartRetrieveQueryKey() });
        await queryClient.invalidateQueries({ queryKey: getOrdersListQueryKey() });
      },
    },
  });
}

export function useOrders() {
  return useOrdersList();
}

export function useOrder(number: string) {
  return useOrdersRetrieve(number);
}

function orderWriteOptions(queryClient: ReturnType<typeof useQueryClient>) {
  return {
    onSuccess: async (_result: unknown, variables: { number: string }) => {
      await queryClient.invalidateQueries({
        queryKey: getOrdersRetrieveQueryKey(variables.number),
      });
      await queryClient.invalidateQueries({ queryKey: getOrdersListQueryKey() });
    },
  };
}

export function useCancelOrder() {
  return useOrdersCancel({ mutation: orderWriteOptions(useQueryClient()) });
}

export function useRefundOrder() {
  return useOrdersRefund({ mutation: orderWriteOptions(useQueryClient()) });
}

// ── Help centre ──────────────────────────────────────────────────────────────────────────────

export function useArticles(q: string) {
  return useSupportArticlesList(
    { q: q.trim() || undefined },
    { query: { placeholderData: keepPreviousData } },
  );
}

/** The list endpoint returns an excerpt; the body only comes from the detail route, so it is
 *  fetched when a reader actually opens the article. */
export function useArticle(slug: string | null) {
  return useSupportArticlesRetrieve(slug ?? "", { query: { enabled: Boolean(slug) } });
}

export function useCreateTicket() {
  return useSupportTicketsCreate();
}

// ── Auth ─────────────────────────────────────────────────────────────────────────────────────

/** Signing in changes who every other query on the page belongs to — including the cart, which
 *  the backend merges from the anonymous session. */
function authWriteOptions(queryClient: ReturnType<typeof useQueryClient>) {
  return { onSuccess: async () => queryClient.invalidateQueries() };
}

export function useLogin() {
  return useAuthLogin({ mutation: authWriteOptions(useQueryClient()) });
}

export function useRegister() {
  return useAuthRegister({ mutation: authWriteOptions(useQueryClient()) });
}

/** The full account, including its addresses — checkout needs them to name a delivery address.
 *  `/auth/me` answers 403 when signed out, so the caller gates it rather than retrying. */
export function useAccount(enabled: boolean) {
  return useAuthMe({ query: { enabled, retry: false } });
}

// ── Agent ────────────────────────────────────────────────────────────────────────────────────

export function useAgentChat() {
  const queryClient = useQueryClient();
  return useAgentChatGenerated({
    mutation: {
      // The agent's tools write: one turn can fill the cart, place an order or issue a refund.
      // Nothing on screen may still be showing the state from before it did.
      onSuccess: async () => {
        await queryClient.invalidateQueries({ queryKey: sessionKeys.cart });
        await queryClient.invalidateQueries({ queryKey: getCartRetrieveQueryKey() });
        await queryClient.invalidateQueries({ queryKey: getOrdersListQueryKey() });
      },
    },
  });
}

/** The transcript for a resumed thread. `retry: false` is load-bearing, not tuning: the endpoint
 *  answers 404 for a key this caller may not use (a signed-out session, another account), and the
 *  chat panel treats that 404 as "forget the stored key". Three retries would delay the recovery
 *  by seconds and print three 404s per reload for a conversation that is never coming back. */
export function useConversation(key: string | null) {
  return useAgentConversation(key ?? "", { query: { enabled: Boolean(key), retry: false } });
}
