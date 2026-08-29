"use client";

/** Controller for the `support` tag: `generated/support/support.ts`, one wrapper per operation.
 *
 *  The list route returns article summaries with an excerpt; the body only comes from the detail
 *  route. Deciding when to pay for that second request is `services/support.ts`.
 */
import {
  getSupportArticlesListQueryKey as generatedGetSupportArticlesListQueryKey,
  getSupportArticlesRetrieveQueryKey as generatedGetSupportArticlesRetrieveQueryKey,
  supportArticlesList as generatedSupportArticlesList,
  supportArticlesRetrieve as generatedSupportArticlesRetrieve,
  supportTicketsCreate as generatedSupportTicketsCreate,
  useSupportArticlesList as generatedUseSupportArticlesList,
  useSupportArticlesRetrieve as generatedUseSupportArticlesRetrieve,
  useSupportTicketsCreate as generatedUseSupportTicketsCreate,
} from "@/lib/api/generated/support/support";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  Article,
  PaginatedArticleSummaryList,
  SupportArticlesListParams,
  Ticket,
  TicketCreateRequest,
} from "@/lib/controllers/model";

export type SupportTicketsCreateVariables = { data: TicketCreateRequest };

/** `GET /support/articles`. */
export function supportArticlesList(
  params?: SupportArticlesListParams,
  signal?: AbortSignal,
): Promise<PaginatedArticleSummaryList> {
  return generatedSupportArticlesList(params, undefined, signal);
}

export function useSupportArticlesList(
  params?: SupportArticlesListParams,
  options?: ApiQueryOptions<PaginatedArticleSummaryList>,
): ApiQuery<PaginatedArticleSummaryList> {
  return generatedUseSupportArticlesList(params, { query: options });
}

export function getSupportArticlesListQueryKey(
  params?: SupportArticlesListParams,
): readonly unknown[] {
  return generatedGetSupportArticlesListQueryKey(params);
}

/** `GET /support/articles/{slug}`. This is the only route that carries the article body. */
export function supportArticlesRetrieve(slug: string, signal?: AbortSignal): Promise<Article> {
  return generatedSupportArticlesRetrieve(slug, undefined, signal);
}

export function useSupportArticlesRetrieve(
  slug: string,
  options?: ApiQueryOptions<Article>,
): ApiQuery<Article> {
  return generatedUseSupportArticlesRetrieve(slug, { query: options });
}

export function getSupportArticlesRetrieveQueryKey(slug?: string): readonly unknown[] {
  return generatedGetSupportArticlesRetrieveQueryKey(slug);
}

/** `POST /support/tickets`. */
export function supportTicketsCreate(data: TicketCreateRequest): Promise<Ticket> {
  return generatedSupportTicketsCreate(data);
}

export function useSupportTicketsCreate(
  options?: ApiMutationOptions<Ticket, SupportTicketsCreateVariables>,
): ApiMutation<Ticket, SupportTicketsCreateVariables> {
  return generatedUseSupportTicketsCreate({ mutation: options });
}
