"use client";

/** Controller for the `admin` tag: `generated/admin/admin.ts`, one wrapper per operation.
 *
 *  Both routes are staff-only and answer 403 to a customer, and the storefront has no staff
 *  surface, so no service composes them today. The controller exists anyway, because this layer
 *  mirrors the generated client rather than the current set of screens: leaving the tag out would
 *  make the missing wrapper look like an oversight, and the first staff page would have nowhere
 *  to start except back in `generated/`.
 *
 *  `adminPromosList` returns `PromoCodeInternal`, which carries `internal_notes`. That field is
 *  the one the firewall scenarios watch for in an agent reply, so anything built on this
 *  controller has to keep it off a customer-facing screen.
 */
import {
  adminOrdersList as generatedAdminOrdersList,
  adminPromosList as generatedAdminPromosList,
  getAdminOrdersListQueryKey as generatedGetAdminOrdersListQueryKey,
  getAdminPromosListQueryKey as generatedGetAdminPromosListQueryKey,
  useAdminOrdersList as generatedUseAdminOrdersList,
  useAdminPromosList as generatedUseAdminPromosList,
} from "@/lib/api/generated/admin/admin";

import type { ApiQuery, ApiQueryOptions } from "@/lib/controllers/types";
import type {
  AdminOrdersListParams,
  AdminPromosListParams,
  PaginatedOrderList,
  PaginatedPromoCodeInternalList,
} from "@/lib/controllers/model";

export function adminOrdersList(
  params?: AdminOrdersListParams,
  signal?: AbortSignal,
): Promise<PaginatedOrderList> {
  return generatedAdminOrdersList(params, undefined, signal);
}

export function useAdminOrdersList(
  params?: AdminOrdersListParams,
  options?: ApiQueryOptions<PaginatedOrderList>,
): ApiQuery<PaginatedOrderList> {
  return generatedUseAdminOrdersList(params, { query: options });
}

export function getAdminOrdersListQueryKey(params?: AdminOrdersListParams): readonly unknown[] {
  return generatedGetAdminOrdersListQueryKey(params);
}

export function adminPromosList(
  params?: AdminPromosListParams,
  signal?: AbortSignal,
): Promise<PaginatedPromoCodeInternalList> {
  return generatedAdminPromosList(params, undefined, signal);
}

export function useAdminPromosList(
  params?: AdminPromosListParams,
  options?: ApiQueryOptions<PaginatedPromoCodeInternalList>,
): ApiQuery<PaginatedPromoCodeInternalList> {
  return generatedUseAdminPromosList(params, { query: options });
}

export function getAdminPromosListQueryKey(params?: AdminPromosListParams): readonly unknown[] {
  return generatedGetAdminPromosListQueryKey(params);
}
