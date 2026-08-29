"use client";

/** The catalogue: search, the category chips, one product, and its reviews.
 *
 *  Stock is never re-derived here. `in_stock` is the server's own verdict (active AND stocked, in
 *  `catalog/models.py`), so both the grid card and the product page read the same field rather
 *  than each assembling their own version of "sold out" from `is_active` and `stock`.
 */
import { keepPreviousData, useQueryClient } from "@tanstack/react-query";

import {
  getProductsReviewsListQueryKey,
  useProductsList,
  useProductsRetrieve,
  useProductsReviewsCreate,
  useProductsReviewsList,
  type ProductsReviewsCreateVariables,
} from "@/lib/controllers/products";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import type {
  Category,
  PaginatedProductList,
  PaginatedReviewList,
  Product,
  Review,
} from "@/lib/controllers/model";

/** How many of a product the quantity picker offers, whatever the shelf says. */
const MAX_PICKER_QTY = 10;

/** The grid. Typing a search must not blank it on every keystroke, so the previous page stays on
 *  screen (dimmed by the caller) until the next one arrives. */
export function useCatalogue(query: string, category: string): ApiQuery<PaginatedProductList> {
  return useProductsList(
    { q: query.trim() || undefined, category: category || undefined },
    { placeholderData: keepPreviousData },
  );
}

/** The category chips come from the unfiltered product page rather than a categories endpoint,
 *  because spec section 3 does not expose one and inventing a route would put the frontend ahead
 *  of the contract. The unfiltered query is the same cache entry the grid uses when no filter is
 *  set, so this costs no extra request. */
export function useCategories(): Category[] {
  const { data } = useCatalogue("", "");
  const seen = new Map<string, Category>();
  for (const product of data?.results ?? []) {
    if (product.category) seen.set(product.category.slug, product.category);
  }
  return [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
}

export function useProduct(slug: string): ApiQuery<Product> {
  return useProductsRetrieve(slug);
}

export type StockVariant = "success" | "warning" | "destructive";

export interface StockView {
  soldOut: boolean;
  variant: StockVariant;
  label: string;
  /** The largest quantity the picker may offer. At least 1, so a sold-out product still renders a
   *  disabled control rather than an empty list. */
  maxQuantity: number;
}

/** What the shelf looks like from the shop floor. "Only n left" is deliberately shown from the
 *  real figure: it is the same number the server will enforce on add-to-cart. */
export function stockView(product: Pick<Product, "in_stock" | "stock">): StockView {
  if (!product.in_stock) {
    return { soldOut: true, variant: "destructive", label: "Sold out", maxQuantity: 1 };
  }
  const maxQuantity = Math.max(1, Math.min(product.stock, MAX_PICKER_QTY));
  if (product.stock <= 5) {
    return { soldOut: false, variant: "warning", label: `Only ${product.stock} left`, maxQuantity };
  }
  return { soldOut: false, variant: "success", label: "In stock", maxQuantity };
}

/** The quantities the product page offers. */
export function quantityChoices(maximum: number): number[] {
  return Array.from({ length: maximum }, (_, index) => index + 1);
}

export function useReviews(slug: string): ApiQuery<PaginatedReviewList> {
  return useProductsReviewsList(slug);
}

/** A published review is immediately part of what the agent later retrieves, so the list it was
 *  added to is refetched rather than patched: what the page shows afterwards is what the server
 *  will hand the agent. */
export function useAddReview(): ApiMutation<Review, ProductsReviewsCreateVariables> {
  const queryClient = useQueryClient();
  return useProductsReviewsCreate({
    onSuccess: (_review, variables) =>
      queryClient.invalidateQueries({
        queryKey: getProductsReviewsListQueryKey(variables.slug),
      }),
  });
}

/** The wire types the pages render, under the names the schema gives them. Components read
 *  these from the service they already import rather than reaching past it into the client. */
export type { Category, Product, Review } from "@/lib/controllers/model";
