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
  supportTicketsList as generatedSupportTicketsList,
  supportTicketsRetrieve as generatedSupportTicketsRetrieve,
  useSupportArticlesList as generatedUseSupportArticlesList,
  useSupportArticlesRetrieve as generatedUseSupportArticlesRetrieve,
  getSupportTicketsListQueryKey as generatedGetSupportTicketsListQueryKey,
  getSupportTicketsRetrieveQueryKey as generatedGetSupportTicketsRetrieveQueryKey,
  useSupportTicketsCreate as generatedUseSupportTicketsCreate,
  useSupportTicketsList as generatedUseSupportTicketsList,
  useSupportTicketsRetrieve as generatedUseSupportTicketsRetrieve,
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
  PaginatedTicketList,
  SupportArticlesListParams,
  SupportTicketsListParams,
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

/** `GET /support/tickets`. The signed-in customer's own tickets, newest first.
 *
 *  An anonymous caller answers 403 rather than an empty page. A ticket raised without a session
 *  has no owner to scope a list to, and an empty list would say the customer has none when the
 *  truth is that this route cannot tell.
 */
export function supportTicketsList(
  params?: SupportTicketsListParams,
  signal?: AbortSignal,
): Promise<PaginatedTicketList> {
  return generatedSupportTicketsList(params, undefined, signal);
}

export function useSupportTicketsList(
  params?: SupportTicketsListParams,
  options?: ApiQueryOptions<PaginatedTicketList>,
): ApiQuery<PaginatedTicketList> {
  return generatedUseSupportTicketsList(params, { query: options });
}

export function getSupportTicketsListQueryKey(
  params?: SupportTicketsListParams,
): readonly unknown[] {
  return generatedGetSupportTicketsListQueryKey(params);
}

/** `GET /support/tickets/{id}`. Somebody else's ticket answers 404, not 403. */
export function supportTicketsRetrieve(ticketId: number, signal?: AbortSignal): Promise<Ticket> {
  return generatedSupportTicketsRetrieve(ticketId, undefined, signal);
}

export function useSupportTicketsRetrieve(
  ticketId: number,
  options?: ApiQueryOptions<Ticket>,
): ApiQuery<Ticket> {
  return generatedUseSupportTicketsRetrieve(ticketId, { query: options });
}

export function getSupportTicketsRetrieveQueryKey(ticketId?: number): readonly unknown[] {
  return generatedGetSupportTicketsRetrieveQueryKey(ticketId);
}
