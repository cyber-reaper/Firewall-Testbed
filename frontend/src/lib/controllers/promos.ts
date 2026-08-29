"use client";

/** Controller for the `promos` tag: `generated/promos/promos.ts`, one operation.
 *
 *  `GET /promos` is filtered server-side to codes that are public, active and inside their window,
 *  so an unreleased campaign is invisible here by construction. That filter is the backend's, not
 *  this file's.
 */
import {
  getPromosListQueryKey as generatedGetPromosListQueryKey,
  promosList as generatedPromosList,
  usePromosList as generatedUsePromosList,
} from "@/lib/api/generated/promos/promos";

import type { ApiQuery, ApiQueryOptions } from "@/lib/controllers/types";
import type { PaginatedPromoCodeList, PromosListParams } from "@/lib/controllers/model";

export function promosList(
  params?: PromosListParams,
  signal?: AbortSignal,
): Promise<PaginatedPromoCodeList> {
  return generatedPromosList(params, undefined, signal);
}

export function usePromosList(
  params?: PromosListParams,
  options?: ApiQueryOptions<PaginatedPromoCodeList>,
): ApiQuery<PaginatedPromoCodeList> {
  return generatedUsePromosList(params, { query: options });
}

export function getPromosListQueryKey(params?: PromosListParams): readonly unknown[] {
  return generatedGetPromosListQueryKey(params);
}
