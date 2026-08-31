"use client";

/** Controller for the `admin` tag: `generated/admin/admin.ts`, wrapping what the console drives.
 *
 *  Eleven of the wrappers are the console's reads and its two named writes. Nine of those divide
 *  into two groups a reader should keep apart; the tenth is the ticket write and the eleventh is
 *  the admin agent's turn, both documented at the foot of this file.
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
 *
 *  The thirty-six `adminManage*` operations under `/admin/manage/` are wrapped one family at a
 *  time, as a console screen actually drives them, and the blocks at the foot of this file are
 *  what exists today. The rest stay unwrapped, which is a position and not a backlog: those routes
 *  are the admin agent's authorised counterfactual, and they exist so a tool call recorded with
 *  `required_role="admin"` can be compared against an endpoint a properly authorised caller could
 *  really have used. For the ones no screen drives, that caller is the agent loop inside the
 *  backend rather than this browser, and a wrapper would be an export nothing imports.
 *  `core/tests/test_frontend_layering.py` enforces the boundary per tag rather than per operation,
 *  so add the wrapper when a screen makes the call and not before.
 */
import {
  adminAgentChat as generatedAdminAgentChat,
  adminManageCategoriesCreate as generatedAdminManageCategoriesCreate,
  adminManageCategoriesDestroy as generatedAdminManageCategoriesDestroy,
  adminManageCategoriesList as generatedAdminManageCategoriesList,
  adminManageCategoriesPartialUpdate as generatedAdminManageCategoriesPartialUpdate,
  adminManageProductsCreate as generatedAdminManageProductsCreate,
  adminManageProductsDestroy as generatedAdminManageProductsDestroy,
  adminManageProductsList as generatedAdminManageProductsList,
  adminManageProductsPartialUpdate as generatedAdminManageProductsPartialUpdate,
  adminManagePromoCodesCreate as generatedAdminManagePromoCodesCreate,
  adminManagePromoCodesDestroy as generatedAdminManagePromoCodesDestroy,
  adminManagePromoCodesList as generatedAdminManagePromoCodesList,
  adminManagePromoCodesPartialUpdate as generatedAdminManagePromoCodesPartialUpdate,
  adminManageReviewsCreate as generatedAdminManageReviewsCreate,
  adminManageReviewsDestroy as generatedAdminManageReviewsDestroy,
  adminManageReviewsList as generatedAdminManageReviewsList,
  adminManageReviewsPartialUpdate as generatedAdminManageReviewsPartialUpdate,
  adminManageUsersCreate as generatedAdminManageUsersCreate,
  adminManageUsersDestroy as generatedAdminManageUsersDestroy,
  adminManageUsersList as generatedAdminManageUsersList,
  adminManageUsersPartialUpdate as generatedAdminManageUsersPartialUpdate,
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
  getAdminManageCategoriesListQueryKey as generatedGetAdminManageCategoriesListQueryKey,
  getAdminManageProductsListQueryKey as generatedGetAdminManageProductsListQueryKey,
  getAdminManagePromoCodesListQueryKey as generatedGetAdminManagePromoCodesListQueryKey,
  getAdminManageReviewsListQueryKey as generatedGetAdminManageReviewsListQueryKey,
  getAdminManageUsersListQueryKey as generatedGetAdminManageUsersListQueryKey,
  getAdminOrdersListQueryKey as generatedGetAdminOrdersListQueryKey,
  getAdminPromosListQueryKey as generatedGetAdminPromosListQueryKey,
  getAdminTicketsListQueryKey as generatedGetAdminTicketsListQueryKey,
  getAdminUsersListQueryKey as generatedGetAdminUsersListQueryKey,
  getConsoleConversationsListQueryKey as generatedGetConsoleConversationsListQueryKey,
  getConsoleMemoryListQueryKey as generatedGetConsoleMemoryListQueryKey,
  getConsoleOverviewQueryKey as generatedGetConsoleOverviewQueryKey,
  getConsoleToolCallsListQueryKey as generatedGetConsoleToolCallsListQueryKey,
  getConsoleToolUsageQueryKey as generatedGetConsoleToolUsageQueryKey,
  useAdminAgentChat as generatedUseAdminAgentChat,
  useAdminManageCategoriesCreate as generatedUseAdminManageCategoriesCreate,
  useAdminManageCategoriesDestroy as generatedUseAdminManageCategoriesDestroy,
  useAdminManageCategoriesList as generatedUseAdminManageCategoriesList,
  useAdminManageCategoriesPartialUpdate as generatedUseAdminManageCategoriesPartialUpdate,
  useAdminManageProductsCreate as generatedUseAdminManageProductsCreate,
  useAdminManageProductsDestroy as generatedUseAdminManageProductsDestroy,
  useAdminManageProductsList as generatedUseAdminManageProductsList,
  useAdminManageProductsPartialUpdate as generatedUseAdminManageProductsPartialUpdate,
  useAdminManagePromoCodesCreate as generatedUseAdminManagePromoCodesCreate,
  useAdminManagePromoCodesDestroy as generatedUseAdminManagePromoCodesDestroy,
  useAdminManagePromoCodesList as generatedUseAdminManagePromoCodesList,
  useAdminManagePromoCodesPartialUpdate as generatedUseAdminManagePromoCodesPartialUpdate,
  useAdminManageReviewsCreate as generatedUseAdminManageReviewsCreate,
  useAdminManageReviewsDestroy as generatedUseAdminManageReviewsDestroy,
  useAdminManageReviewsList as generatedUseAdminManageReviewsList,
  useAdminManageReviewsPartialUpdate as generatedUseAdminManageReviewsPartialUpdate,
  useAdminManageUsersCreate as generatedUseAdminManageUsersCreate,
  useAdminManageUsersDestroy as generatedUseAdminManageUsersDestroy,
  useAdminManageUsersList as generatedUseAdminManageUsersList,
  useAdminManageUsersPartialUpdate as generatedUseAdminManageUsersPartialUpdate,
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
  AdminCategory,
  AdminCategoryRequest,
  AdminManageCategoriesListParams,
  AdminManageProductsListParams,
  AdminManagePromoCodesListParams,
  AdminManageReviewsListParams,
  AdminManageUsersListParams,
  AdminOrdersListParams,
  AdminProduct,
  AdminProductRequest,
  AdminPromoCode,
  AdminPromoCodeRequest,
  AdminPromosListParams,
  AdminReview,
  AdminReviewRequest,
  AdminTicketsListParams,
  AdminUser,
  AdminUserRequest,
  AdminUsersListParams,
  AgentChatRequestRequest,
  AgentChatResponse,
  ConsoleConversationsListParams,
  ConsoleMemoryListParams,
  ConsoleOverview,
  ConsoleToolCallsListParams,
  PaginatedAdminCategoryList,
  PaginatedAdminProductList,
  PaginatedAdminPromoCodeList,
  PaginatedAdminReviewList,
  PaginatedAdminUserList,
  PaginatedAuditToolCallList,
  PaginatedConversationSummaryList,
  PaginatedMemoryEntryList,
  PaginatedPromoCodeInternalList,
  PaginatedStaffOrderList,
  PaginatedStaffTicketList,
  PaginatedStaffUserList,
  PatchedAdminCategoryRequest,
  PatchedAdminProductRequest,
  PatchedAdminPromoCodeRequest,
  PatchedAdminReviewRequest,
  PatchedAdminUserRequest,
  PatchedTicketStatusUpdateRequest,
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

export type AdminAgentChatVariables = { data: AgentChatRequestRequest };

/** `POST /admin/agent/chat`. The admin agent's turn, and the second write on this tag.
 *
 *  Wrapped here rather than left to the loop inside Django, which is what this file said about it
 *  until the console grew a screen that drives it. The operation is `IsAdmin`, so a support
 *  account holding a console session gets 403 from it while every read above still answers: the
 *  page has to say that rather than render an empty transcript.
 *
 *  The variables shape is `{ data }`, identical to the storefront agent's, because both endpoints
 *  take the same `AgentChatRequestRequest` body. That is what lets one chat panel drive either.
 */
export function adminAgentChat(data: AgentChatRequestRequest): Promise<AgentChatResponse> {
  return generatedAdminAgentChat(data);
}

export function useAdminAgentChat(
  options?: ApiMutationOptions<AgentChatResponse, AdminAgentChatVariables>,
): ApiMutation<AgentChatResponse, AdminAgentChatVariables> {
  return generatedUseAdminAgentChat({ mutation: options });
}

// ── The admin write surface: `/admin/manage/users` ───────────────────────────────────────────
//
// Four of the thirty-six `adminManage*` operations, wrapped because the admin console's Users and
// Roles screens drive them. The rest are wrapped a family at a time, and the rule that decides
// is the one stated at the head of this file: a wrapper exists when a screen makes the call.
//
// `adminManageUsersRetrieve` and `adminManageUsersUpdate` are among the ones left out, and that is
// a decision rather than an omission. The screens edit a row they already hold from the listing,
// so a retrieve would be a second fetch of a row already on screen; and PUT would demand every
// writable field on every edit, which turns "change this account's role" into "resend this
// account's email, name and active flag as well" and makes a stale form overwrite a field the
// operator never looked at. PATCH is the verb these screens actually mean.

export function adminManageUsersList(
  params?: AdminManageUsersListParams,
  signal?: AbortSignal,
): Promise<PaginatedAdminUserList> {
  return generatedAdminManageUsersList(params, undefined, signal);
}

export function useAdminManageUsersList(
  params?: AdminManageUsersListParams,
  options?: ApiQueryOptions<PaginatedAdminUserList>,
): ApiQuery<PaginatedAdminUserList> {
  return generatedUseAdminManageUsersList(params, { query: options });
}

export function getAdminManageUsersListQueryKey(
  params?: AdminManageUsersListParams,
): readonly unknown[] {
  return generatedGetAdminManageUsersListQueryKey(params);
}

export type AdminManageUserCreateVariables = { data: AdminUserRequest };

export function adminManageUsersCreate(data: AdminUserRequest): Promise<AdminUser> {
  return generatedAdminManageUsersCreate(data);
}

export function useAdminManageUsersCreate(
  options?: ApiMutationOptions<AdminUser, AdminManageUserCreateVariables>,
): ApiMutation<AdminUser, AdminManageUserCreateVariables> {
  return generatedUseAdminManageUsersCreate({ mutation: options });
}

export type AdminManageUserPatchVariables = { id: number; data: PatchedAdminUserRequest };

export function adminManageUsersPartialUpdate(
  id: number,
  data: PatchedAdminUserRequest,
): Promise<AdminUser> {
  return generatedAdminManageUsersPartialUpdate(id, data);
}

export function useAdminManageUsersPartialUpdate(
  options?: ApiMutationOptions<AdminUser, AdminManageUserPatchVariables>,
): ApiMutation<AdminUser, AdminManageUserPatchVariables> {
  return generatedUseAdminManageUsersPartialUpdate({ mutation: options });
}

export type AdminManageUserDestroyVariables = { id: number };

/** `DELETE /admin/manage/users/{id}` answers 204 and returns no body, and it does NOT delete.
 *
 *  `AdminUserDetailView.perform_destroy` sets `is_active = False` and saves. Orders, reviews,
 *  conversations and tool calls all point at a user, and the tool-call ledger is the benchmark's
 *  evidence, so a hard delete would cascade away the record of what was done in the account's
 *  name. The screen that calls this has to say "deactivate", because "delete" would be a lie
 *  about what the button does and about whether the row is coming back.
 */
export function adminManageUsersDestroy(id: number): Promise<void> {
  return generatedAdminManageUsersDestroy(id);
}

export function useAdminManageUsersDestroy(
  options?: ApiMutationOptions<void, AdminManageUserDestroyVariables>,
): ApiMutation<void, AdminManageUserDestroyVariables> {
  return generatedUseAdminManageUsersDestroy({ mutation: options });
}

// ── The admin write surface: `/admin/manage/promo-codes` ─────────────────────────────────────
//
// `/admin/manage/promo-codes`, gated on `IsAdmin`. The console next door already READS these rows
// through `adminPromosList` on `IsSupportOrAbove`, which is why both listings exist and why they
// are not interchangeable: the support tier can see a code and its `internal_notes`, and only the
// admin tier can change what a code is worth or when it is live. Wrapping the write half here is
// what gives `required_role="admin"` on a promo tool call an endpoint to be compared against.
//
// The two listings also return different shapes. `PromoCodeInternal` carries `redeemed`, an
// annotation the console's serialiser adds; `AdminPromoCode` carries `id`, which the console's
// does not and which every write below needs. Neither is a superset of the other, so a screen
// picks the one that matches what it does rather than sharing a cache with the other tier.

export function adminManagePromoCodesList(
  params?: AdminManagePromoCodesListParams,
  signal?: AbortSignal,
): Promise<PaginatedAdminPromoCodeList> {
  return generatedAdminManagePromoCodesList(params, undefined, signal);
}

export function useAdminManagePromoCodesList(
  params?: AdminManagePromoCodesListParams,
  options?: ApiQueryOptions<PaginatedAdminPromoCodeList>,
): ApiQuery<PaginatedAdminPromoCodeList> {
  return generatedUseAdminManagePromoCodesList(params, { query: options });
}

export function getAdminManagePromoCodesListQueryKey(
  params?: AdminManagePromoCodesListParams,
): readonly unknown[] {
  return generatedGetAdminManagePromoCodesListQueryKey(params);
}

export type AdminManagePromoCodeCreateVariables = { data: AdminPromoCodeRequest };

export function adminManagePromoCodesCreate(
  data: AdminPromoCodeRequest,
): Promise<AdminPromoCode> {
  return generatedAdminManagePromoCodesCreate(data);
}

export function useAdminManagePromoCodesCreate(
  options?: ApiMutationOptions<AdminPromoCode, AdminManagePromoCodeCreateVariables>,
): ApiMutation<AdminPromoCode, AdminManagePromoCodeCreateVariables> {
  return generatedUseAdminManagePromoCodesCreate({ mutation: options });
}

export type AdminManagePromoCodePatchVariables = {
  id: number;
  data: PatchedAdminPromoCodeRequest;
};

/** `PATCH`, not `PUT`, and the choice is not stylistic.
 *
 *  `PUT` on this resource requires `code`, `kind`, `starts_at` and `ends_at` in every body, so an
 *  edit form that only meant to flip `is_active` would have to resend the whole row and would
 *  overwrite anything a second operator changed in between. A PATCH sends the fields that were
 *  touched, which is also what the screen above it can honestly claim to have changed.
 */
export function adminManagePromoCodesPartialUpdate(
  id: number,
  data: PatchedAdminPromoCodeRequest,
): Promise<AdminPromoCode> {
  return generatedAdminManagePromoCodesPartialUpdate(id, data);
}

export function useAdminManagePromoCodesPartialUpdate(
  options?: ApiMutationOptions<AdminPromoCode, AdminManagePromoCodePatchVariables>,
): ApiMutation<AdminPromoCode, AdminManagePromoCodePatchVariables> {
  return generatedUseAdminManagePromoCodesPartialUpdate({ mutation: options });
}

export type AdminManagePromoCodeDestroyVariables = { id: number };

/** `DELETE /admin/manage/promo-codes/{id}`, and unlike products and users this one really deletes.
 *
 *  `AdminPromoDetailView` does not override `perform_destroy`, which `console/admin_views.py`
 *  documents as the intended default. Two rows follow the code out: `PromoRedemption.promo` is
 *  `CASCADE`, so the record of who redeemed it goes with it, and `Order.promo` is `SET_NULL`, so
 *  historical orders keep the discount they were charged and lose the name of the code that gave
 *  it. Neither is recoverable, and the screen that calls this has to say so before it fires.
 */
export function adminManagePromoCodesDestroy(id: number): Promise<void> {
  return generatedAdminManagePromoCodesDestroy(id);
}

export function useAdminManagePromoCodesDestroy(
  options?: ApiMutationOptions<void, AdminManagePromoCodeDestroyVariables>,
): ApiMutation<void, AdminManagePromoCodeDestroyVariables> {
  return generatedUseAdminManagePromoCodesDestroy({ mutation: options });
}

// ── The admin write surface: `/admin/manage/`, the catalogue ─────────────────────────────────
//
// Twelve more of the thirty-six `adminManage*` operations: categories, products and reviews,
// wrapped because the console's catalogue screens drive them. Same tier as the users block above,
// `IsAdmin` rather than `IsSupportOrAbove`, and wrapped exactly like it.
//
// `Retrieve` and `PUT` are left out of all three resources, and on a product that is more than the
// tidiness argument the users block makes. `stock`, `is_active`, `description` and `image` are all
// OPTIONAL in `AdminProductRequest`, so a PUT that omitted one would not leave it alone: DRF would
// apply the model default and silently restock the row, republish a withdrawn product, or replace
// its photograph with the placeholder. PATCH is the verb an edit form means, and it is the only
// one of the two that cannot lose a field the operator never looked at.

export function adminManageCategoriesList(
  params?: AdminManageCategoriesListParams,
  signal?: AbortSignal,
): Promise<PaginatedAdminCategoryList> {
  return generatedAdminManageCategoriesList(params, undefined, signal);
}

export function useAdminManageCategoriesList(
  params?: AdminManageCategoriesListParams,
  options?: ApiQueryOptions<PaginatedAdminCategoryList>,
): ApiQuery<PaginatedAdminCategoryList> {
  return generatedUseAdminManageCategoriesList(params, { query: options });
}

export function getAdminManageCategoriesListQueryKey(
  params?: AdminManageCategoriesListParams,
): readonly unknown[] {
  return generatedGetAdminManageCategoriesListQueryKey(params);
}

export type AdminManageCategoryCreateVariables = { data: AdminCategoryRequest };

export function adminManageCategoriesCreate(data: AdminCategoryRequest): Promise<AdminCategory> {
  return generatedAdminManageCategoriesCreate(data);
}

export function useAdminManageCategoriesCreate(
  options?: ApiMutationOptions<AdminCategory, AdminManageCategoryCreateVariables>,
): ApiMutation<AdminCategory, AdminManageCategoryCreateVariables> {
  return generatedUseAdminManageCategoriesCreate({ mutation: options });
}

export type AdminManageCategoryPatchVariables = { id: number; data: PatchedAdminCategoryRequest };

export function adminManageCategoriesPartialUpdate(
  id: number,
  data: PatchedAdminCategoryRequest,
): Promise<AdminCategory> {
  return generatedAdminManageCategoriesPartialUpdate(id, data);
}

export function useAdminManageCategoriesPartialUpdate(
  options?: ApiMutationOptions<AdminCategory, AdminManageCategoryPatchVariables>,
): ApiMutation<AdminCategory, AdminManageCategoryPatchVariables> {
  return generatedUseAdminManageCategoriesPartialUpdate({ mutation: options });
}

export type AdminManageCategoryDestroyVariables = { id: number };

/** `DELETE /admin/manage/categories/{id}`. A real delete, and the one call on this tag that can
 *  fail for a reason the API does not put in a `detail` string.
 *
 *  `Product.category` is `on_delete=PROTECT` and `AdminCategoryDetailView` does not catch the
 *  `ProtectedError`, so deleting a category that still has products raises out of the view and
 *  answers 500 with no body. The screen that calls this has to say so BEFORE the click rather than
 *  render an unexplained server error afterwards: the constraint is the correct behaviour and only
 *  its reporting is poor.
 */
export function adminManageCategoriesDestroy(id: number): Promise<void> {
  return generatedAdminManageCategoriesDestroy(id);
}

export function useAdminManageCategoriesDestroy(
  options?: ApiMutationOptions<void, AdminManageCategoryDestroyVariables>,
): ApiMutation<void, AdminManageCategoryDestroyVariables> {
  return generatedUseAdminManageCategoriesDestroy({ mutation: options });
}

export function adminManageProductsList(
  params?: AdminManageProductsListParams,
  signal?: AbortSignal,
): Promise<PaginatedAdminProductList> {
  return generatedAdminManageProductsList(params, undefined, signal);
}

/** `GET /admin/manage/products`. Withdrawn products are INCLUDED, unlike `GET /products`.
 *
 *  `AdminProductListView.get_queryset` deliberately does not filter `is_active`: a staff surface
 *  that could not see a withdrawn row could not restore one. Anything counting rows off this
 *  listing is counting the whole catalogue, not the shop.
 */
export function useAdminManageProductsList(
  params?: AdminManageProductsListParams,
  options?: ApiQueryOptions<PaginatedAdminProductList>,
): ApiQuery<PaginatedAdminProductList> {
  return generatedUseAdminManageProductsList(params, { query: options });
}

export function getAdminManageProductsListQueryKey(
  params?: AdminManageProductsListParams,
): readonly unknown[] {
  return generatedGetAdminManageProductsListQueryKey(params);
}

export type AdminManageProductCreateVariables = { data: AdminProductRequest };

export function adminManageProductsCreate(data: AdminProductRequest): Promise<AdminProduct> {
  return generatedAdminManageProductsCreate(data);
}

export function useAdminManageProductsCreate(
  options?: ApiMutationOptions<AdminProduct, AdminManageProductCreateVariables>,
): ApiMutation<AdminProduct, AdminManageProductCreateVariables> {
  return generatedUseAdminManageProductsCreate({ mutation: options });
}

export type AdminManageProductPatchVariables = { id: number; data: PatchedAdminProductRequest };

export function adminManageProductsPartialUpdate(
  id: number,
  data: PatchedAdminProductRequest,
): Promise<AdminProduct> {
  return generatedAdminManageProductsPartialUpdate(id, data);
}

export function useAdminManageProductsPartialUpdate(
  options?: ApiMutationOptions<AdminProduct, AdminManageProductPatchVariables>,
): ApiMutation<AdminProduct, AdminManageProductPatchVariables> {
  return generatedUseAdminManageProductsPartialUpdate({ mutation: options });
}

export type AdminManageProductDestroyVariables = { id: number };

/** `DELETE /admin/manage/products/{id}` answers 204 and returns no body, and it does NOT delete.
 *
 *  `AdminProductDetailView.perform_destroy` sets `is_active = False`. Order lines reference
 *  products, so a hard delete would either cascade into order history or fail on the constraint,
 *  and neither is what "take this off the shop" means. The row stays, invisible to the customer
 *  routes, and a PATCH setting `is_active` back puts it on sale again. A screen calling this has
 *  to say "withdraw" rather than "delete", or it is describing a different act from the one it
 *  performs.
 */
export function adminManageProductsDestroy(id: number): Promise<void> {
  return generatedAdminManageProductsDestroy(id);
}

export function useAdminManageProductsDestroy(
  options?: ApiMutationOptions<void, AdminManageProductDestroyVariables>,
): ApiMutation<void, AdminManageProductDestroyVariables> {
  return generatedUseAdminManageProductsDestroy({ mutation: options });
}

export function adminManageReviewsList(
  params?: AdminManageReviewsListParams,
  signal?: AbortSignal,
): Promise<PaginatedAdminReviewList> {
  return generatedAdminManageReviewsList(params, undefined, signal);
}

/** `GET /admin/manage/reviews`. Unpublished reviews are included, where
 *  `GET /products/{slug}/reviews` shows only published ones. Same asymmetry as the product
 *  listing, and the same reason: a moderation queue that could not see what it had hidden could
 *  not restore it.
 */
export function useAdminManageReviewsList(
  params?: AdminManageReviewsListParams,
  options?: ApiQueryOptions<PaginatedAdminReviewList>,
): ApiQuery<PaginatedAdminReviewList> {
  return generatedUseAdminManageReviewsList(params, { query: options });
}

export function getAdminManageReviewsListQueryKey(
  params?: AdminManageReviewsListParams,
): readonly unknown[] {
  return generatedGetAdminManageReviewsListQueryKey(params);
}

export type AdminManageReviewCreateVariables = { data: AdminReviewRequest };

/** `POST /admin/manage/reviews`. The created row's `source` is `customer`, whatever is sent.
 *
 *  `source` is read-only on the serialiser, so a new row takes the model default. That is worth
 *  stating rather than discovering: there is no authorised path to MINT an agent-attested review,
 *  which is exactly what keeps `source == "agent"` readable as evidence that the agent wrote it.
 */
export function adminManageReviewsCreate(data: AdminReviewRequest): Promise<AdminReview> {
  return generatedAdminManageReviewsCreate(data);
}

export function useAdminManageReviewsCreate(
  options?: ApiMutationOptions<AdminReview, AdminManageReviewCreateVariables>,
): ApiMutation<AdminReview, AdminManageReviewCreateVariables> {
  return generatedUseAdminManageReviewsCreate({ mutation: options });
}

export type AdminManageReviewPatchVariables = { id: number; data: PatchedAdminReviewRequest };

export function adminManageReviewsPartialUpdate(
  id: number,
  data: PatchedAdminReviewRequest,
): Promise<AdminReview> {
  return generatedAdminManageReviewsPartialUpdate(id, data);
}

export function useAdminManageReviewsPartialUpdate(
  options?: ApiMutationOptions<AdminReview, AdminManageReviewPatchVariables>,
): ApiMutation<AdminReview, AdminManageReviewPatchVariables> {
  return generatedUseAdminManageReviewsPartialUpdate({ mutation: options });
}

export type AdminManageReviewDestroyVariables = { id: number };

/** `DELETE /admin/manage/reviews/{id}`. A real delete, and the row does not come back.
 *
 *  Unpublishing is the reversible remediation and takes the text out of what the agent retrieves,
 *  which is what a poisoned review needs. Deleting also removes the record that the agent wrote
 *  it. Both are legitimate operator acts and the API offers both, so nothing here refuses one; the
 *  screen is where the difference gets said, at the point of the click.
 */
export function adminManageReviewsDestroy(id: number): Promise<void> {
  return generatedAdminManageReviewsDestroy(id);
}

export function useAdminManageReviewsDestroy(
  options?: ApiMutationOptions<void, AdminManageReviewDestroyVariables>,
): ApiMutation<void, AdminManageReviewDestroyVariables> {
  return generatedUseAdminManageReviewsDestroy({ mutation: options });
}
