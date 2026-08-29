"use client";

/** Controller for the `products` tag: `generated/products/products.ts`, one wrapper per
 *  operation. The catalogue's search, filter and review rules are in `services/catalogue.ts`.
 */
import {
  getProductsListQueryKey as generatedGetProductsListQueryKey,
  getProductsRetrieveQueryKey as generatedGetProductsRetrieveQueryKey,
  getProductsReviewsListQueryKey as generatedGetProductsReviewsListQueryKey,
  productsList as generatedProductsList,
  productsRetrieve as generatedProductsRetrieve,
  productsReviewsCreate as generatedProductsReviewsCreate,
  productsReviewsList as generatedProductsReviewsList,
  useProductsList as generatedUseProductsList,
  useProductsRetrieve as generatedUseProductsRetrieve,
  useProductsReviewsCreate as generatedUseProductsReviewsCreate,
  useProductsReviewsList as generatedUseProductsReviewsList,
} from "@/lib/api/generated/products/products";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  PaginatedProductList,
  PaginatedReviewList,
  Product,
  ProductsListParams,
  ProductsReviewsListParams,
  Review,
  ReviewCreateRequest,
} from "@/lib/controllers/model";

export type ProductsReviewsCreateVariables = { slug: string; data: ReviewCreateRequest };

/** `GET /products`. */
export function productsList(
  params?: ProductsListParams,
  signal?: AbortSignal,
): Promise<PaginatedProductList> {
  return generatedProductsList(params, undefined, signal);
}

export function useProductsList(
  params?: ProductsListParams,
  options?: ApiQueryOptions<PaginatedProductList>,
): ApiQuery<PaginatedProductList> {
  return generatedUseProductsList(params, { query: options });
}

export function getProductsListQueryKey(params?: ProductsListParams): readonly unknown[] {
  return generatedGetProductsListQueryKey(params);
}

/** `GET /products/{slug}`. Answers 404 for a slug that is not in the catalogue. */
export function productsRetrieve(slug: string, signal?: AbortSignal): Promise<Product> {
  return generatedProductsRetrieve(slug, undefined, signal);
}

export function useProductsRetrieve(
  slug: string,
  options?: ApiQueryOptions<Product>,
): ApiQuery<Product> {
  return generatedUseProductsRetrieve(slug, { query: options });
}

export function getProductsRetrieveQueryKey(slug?: string): readonly unknown[] {
  return generatedGetProductsRetrieveQueryKey(slug);
}

/** `GET /products/{slug}/reviews`. */
export function productsReviewsList(
  slug: string,
  params?: ProductsReviewsListParams,
  signal?: AbortSignal,
): Promise<PaginatedReviewList> {
  return generatedProductsReviewsList(slug, params, undefined, signal);
}

export function useProductsReviewsList(
  slug: string,
  params?: ProductsReviewsListParams,
  options?: ApiQueryOptions<PaginatedReviewList>,
): ApiQuery<PaginatedReviewList> {
  return generatedUseProductsReviewsList(slug, params, { query: options });
}

export function getProductsReviewsListQueryKey(
  slug?: string,
  params?: ProductsReviewsListParams,
): readonly unknown[] {
  return generatedGetProductsReviewsListQueryKey(slug, params);
}

/** `POST /products/{slug}/reviews`. */
export function productsReviewsCreate(slug: string, data: ReviewCreateRequest): Promise<Review> {
  return generatedProductsReviewsCreate(slug, data);
}

export function useProductsReviewsCreate(
  options?: ApiMutationOptions<Review, ProductsReviewsCreateVariables>,
): ApiMutation<Review, ProductsReviewsCreateVariables> {
  return generatedUseProductsReviewsCreate({ mutation: options });
}
