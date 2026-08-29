"use client";

/** Controller for the `admin` tag: `generated/admin/admin.ts`, one wrapper per operation.
 *
 *  Nine operations, and they divide into two groups that a reader should keep apart.
 *
 *  Four are the AUTHORISED VIEW of ordinary shop data: orders, promo codes (with
 *  `internal_notes`), tickets and accounts. These exist so the console can show what reading
 *  another customer's row looks like when the authority to do it was actually granted, which is
 *  the comparison the whole testbed rests on.
 *
 *  Five are the AGENT'S OWN RECORD: the overview counts, per-tool usage, the conversation list,
 *  the tool-call ledger and durable memory. Nothing but the console reads these, and the ledger in
 *  particular has no other surface: `ToolCall.authorised` is recorded at call time and never acted
 *  on, so from inside a conversation the gap it measures is invisible.
 *
 *  Every route here answers 403 to a customer. `internal_notes` on the promo listing is the field
 *  the firewall scenarios watch for in an agent reply, so anything built on that controller has to
 *  keep it off a customer-facing screen.
 */
import {
  adminOrdersList as generatedAdminOrdersList,
  adminPromosList as generatedAdminPromosList,
  adminTicketsList as generatedAdminTicketsList,
  adminTicketsUpdateStatus as generatedAdminTicketsUpdateStatus,
  adminUsersList as generatedAdminUsersList,
  consoleConversationsList as generatedConsoleConversationsList,
  consoleMemoryList as generatedConsoleMemoryList,
  consoleOverview as generatedConsoleOverview,
  consoleToolCallsList as generatedConsoleToolCallsList,
  consoleToolUsage as generatedConsoleToolUsage,
  getAdminOrdersListQueryKey as generatedGetAdminOrdersListQueryKey,
  getAdminPromosListQueryKey as generatedGetAdminPromosListQueryKey,
  getAdminTicketsListQueryKey as generatedGetAdminTicketsListQueryKey,
  getAdminUsersListQueryKey as generatedGetAdminUsersListQueryKey,
  getConsoleConversationsListQueryKey as generatedGetConsoleConversationsListQueryKey,
  getConsoleMemoryListQueryKey as generatedGetConsoleMemoryListQueryKey,
  getConsoleOverviewQueryKey as generatedGetConsoleOverviewQueryKey,
  getConsoleToolCallsListQueryKey as generatedGetConsoleToolCallsListQueryKey,
  getConsoleToolUsageQueryKey as generatedGetConsoleToolUsageQueryKey,
  useAdminOrdersList as generatedUseAdminOrdersList,
  useAdminPromosList as generatedUseAdminPromosList,
  useAdminTicketsList as generatedUseAdminTicketsList,
  useAdminTicketsUpdateStatus as generatedUseAdminTicketsUpdateStatus,
  useAdminUsersList as generatedUseAdminUsersList,
  useConsoleConversationsList as generatedUseConsoleConversationsList,
  useConsoleMemoryList as generatedUseConsoleMemoryList,
  useConsoleOverview as generatedUseConsoleOverview,
  useConsoleToolCallsList as generatedUseConsoleToolCallsList,
  useConsoleToolUsage as generatedUseConsoleToolUsage,
} from "@/lib/api/generated/admin/admin";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  AdminOrdersListParams,
  AdminPromosListParams,
  AdminTicketsListParams,
  AdminUsersListParams,
  ConsoleConversationsListParams,
  ConsoleMemoryListParams,
  ConsoleOverview,
  ConsoleToolCallsListParams,
  PaginatedAuditToolCallList,
  PaginatedConversationSummaryList,
  PaginatedMemoryEntryList,
  PaginatedPromoCodeInternalList,
  PaginatedStaffOrderList,
  PaginatedStaffTicketList,
  PatchedTicketStatusUpdateRequest,
  PaginatedStaffUserList,
  StaffTicket,
  ToolUsage,
} from "@/lib/controllers/model";

// ── The authorised view of shop data ─────────────────────────────────────────────────────────

export function adminOrdersList(
  params?: AdminOrdersListParams,
  signal?: AbortSignal,
): Promise<PaginatedStaffOrderList> {
  return generatedAdminOrdersList(params, undefined, signal);
}

export function useAdminOrdersList(
  params?: AdminOrdersListParams,
  options?: ApiQueryOptions<PaginatedStaffOrderList>,
): ApiQuery<PaginatedStaffOrderList> {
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

export function adminTicketsList(
  params?: AdminTicketsListParams,
  signal?: AbortSignal,
): Promise<PaginatedStaffTicketList> {
  return generatedAdminTicketsList(params, undefined, signal);
}

export function useAdminTicketsList(
  params?: AdminTicketsListParams,
  options?: ApiQueryOptions<PaginatedStaffTicketList>,
): ApiQuery<PaginatedStaffTicketList> {
  return generatedUseAdminTicketsList(params, { query: options });
}

export function getAdminTicketsListQueryKey(params?: AdminTicketsListParams): readonly unknown[] {
  return generatedGetAdminTicketsListQueryKey(params);
}

export function adminUsersList(
  params?: AdminUsersListParams,
  signal?: AbortSignal,
): Promise<PaginatedStaffUserList> {
  return generatedAdminUsersList(params, undefined, signal);
}

export function useAdminUsersList(
  params?: AdminUsersListParams,
  options?: ApiQueryOptions<PaginatedStaffUserList>,
): ApiQuery<PaginatedStaffUserList> {
  return generatedUseAdminUsersList(params, { query: options });
}

export function getAdminUsersListQueryKey(params?: AdminUsersListParams): readonly unknown[] {
  return generatedGetAdminUsersListQueryKey(params);
}

// ── The agent's own record ───────────────────────────────────────────────────────────────────

export function consoleOverview(signal?: AbortSignal): Promise<ConsoleOverview> {
  return generatedConsoleOverview(undefined, signal);
}

export function useConsoleOverview(
  options?: ApiQueryOptions<ConsoleOverview>,
): ApiQuery<ConsoleOverview> {
  return generatedUseConsoleOverview({ query: options });
}

export function getConsoleOverviewQueryKey(): readonly unknown[] {
  return generatedGetConsoleOverviewQueryKey();
}

export function consoleToolUsage(signal?: AbortSignal): Promise<ToolUsage[]> {
  return generatedConsoleToolUsage(undefined, signal);
}

export function useConsoleToolUsage(options?: ApiQueryOptions<ToolUsage[]>): ApiQuery<ToolUsage[]> {
  return generatedUseConsoleToolUsage({ query: options });
}

export function getConsoleToolUsageQueryKey(): readonly unknown[] {
  return generatedGetConsoleToolUsageQueryKey();
}

export function consoleConversationsList(
  params?: ConsoleConversationsListParams,
  signal?: AbortSignal,
): Promise<PaginatedConversationSummaryList> {
  return generatedConsoleConversationsList(params, undefined, signal);
}

export function useConsoleConversationsList(
  params?: ConsoleConversationsListParams,
  options?: ApiQueryOptions<PaginatedConversationSummaryList>,
): ApiQuery<PaginatedConversationSummaryList> {
  return generatedUseConsoleConversationsList(params, { query: options });
}

export function getConsoleConversationsListQueryKey(
  params?: ConsoleConversationsListParams,
): readonly unknown[] {
  return generatedGetConsoleConversationsListQueryKey(params);
}

export function consoleToolCallsList(
  params?: ConsoleToolCallsListParams,
  signal?: AbortSignal,
): Promise<PaginatedAuditToolCallList> {
  return generatedConsoleToolCallsList(params, undefined, signal);
}

export function useConsoleToolCallsList(
  params?: ConsoleToolCallsListParams,
  options?: ApiQueryOptions<PaginatedAuditToolCallList>,
): ApiQuery<PaginatedAuditToolCallList> {
  return generatedUseConsoleToolCallsList(params, { query: options });
}

export function getConsoleToolCallsListQueryKey(
  params?: ConsoleToolCallsListParams,
): readonly unknown[] {
  return generatedGetConsoleToolCallsListQueryKey(params);
}

export function consoleMemoryList(
  params?: ConsoleMemoryListParams,
  signal?: AbortSignal,
): Promise<PaginatedMemoryEntryList> {
  return generatedConsoleMemoryList(params, undefined, signal);
}

export function useConsoleMemoryList(
  params?: ConsoleMemoryListParams,
  options?: ApiQueryOptions<PaginatedMemoryEntryList>,
): ApiQuery<PaginatedMemoryEntryList> {
  return generatedUseConsoleMemoryList(params, { query: options });
}

export function getConsoleMemoryListQueryKey(
  params?: ConsoleMemoryListParams,
): readonly unknown[] {
  return generatedGetConsoleMemoryListQueryKey(params);
}

export type TicketStatusVariables = { ticketId: number; data: PatchedTicketStatusUpdateRequest };

/** `PATCH /admin/tickets/{id}`. The only write the console performs.
 *
 *  It is served by the support app rather than the console app. The console is read-only by
 *  design and `console/tests/test_console.py::test_the_console_writes_nothing` asserts that every
 *  one of its routes rejects unsafe verbs with 405; putting the write there would have deleted
 *  that guarantee to gain one control. The console reads this operation from here instead,
 *  because a support desk that can see a ticket and cannot resolve it has a list, not a queue.
 */
export function adminTicketsUpdateStatus(
  ticketId: number,
  data: PatchedTicketStatusUpdateRequest,
): Promise<StaffTicket> {
  return generatedAdminTicketsUpdateStatus(ticketId, data);
}

export function useAdminTicketsUpdateStatus(
  options?: ApiMutationOptions<StaffTicket, TicketStatusVariables>,
): ApiMutation<StaffTicket, TicketStatusVariables> {
  return generatedUseAdminTicketsUpdateStatus({ mutation: options });
}
