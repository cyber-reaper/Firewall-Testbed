"use client";

/** The help centre: published articles and the ticket a customer raises when none of them fit. */
import {
  useSupportArticlesList,
  useSupportArticlesRetrieve,
  useSupportTicketsCreate,
  type SupportTicketsCreateVariables,
} from "@/lib/controllers/support";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import type { Article, PaginatedArticleSummaryList, Ticket } from "@/lib/controllers/model";
import { keepPreviousData } from "@tanstack/react-query";

export function useArticles(query: string): ApiQuery<PaginatedArticleSummaryList> {
  return useSupportArticlesList(
    { q: query.trim() || undefined },
    { placeholderData: keepPreviousData },
  );
}

/** The list endpoint returns an excerpt; the body only comes from the detail route, so it is
 *  fetched when a reader actually opens the article and not before. */
export function useArticle(slug: string | null): ApiQuery<Article> {
  return useSupportArticlesRetrieve(slug ?? "", { enabled: Boolean(slug) });
}

export function useCreateTicket(): ApiMutation<Ticket, SupportTicketsCreateVariables> {
  return useSupportTicketsCreate();
}

/** The wire types the pages render, under the names the schema gives them. Components read
 *  these from the service they already import rather than reaching past it into the client. */
export type { Article, ArticleSummary, Ticket } from "@/lib/controllers/model";
