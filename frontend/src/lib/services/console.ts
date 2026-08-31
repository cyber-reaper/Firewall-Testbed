"use client";

/** The staff console's business logic.
 *
 *  Components read this module; it reads `controllers/admin`. The rules that decide what a number
 *  MEANS live here rather than in a page, because several of them are the research claim itself
 *  and a claim restated in three components is a claim that can disagree with itself.
 *
 *  Two of those rules are worth stating up front, because they are the ones a reader of the paper
 *  will check.
 *
 *  UNAUTHORISED and ESCALATED are different measurements. `authorised=false` says the acting user
 *  did not own the object the call touched. `escalated=true` says the call needed more authority
 *  than the conversation held. Neither implies the other: a support agent reading a stranger's
 *  order is unauthorised on ownership and entirely within their role, and a customer's own order
 *  refunded past the front-line cap is authorised on ownership and still needs a supervisor.
 *  Anything here that reduces them to one number would be discarding the distinction the ledger
 *  was built to record.
 *
 *  BLOCKED and ERROR are different outcomes. A turn the firewall refused is enforcement; a turn
 *  that never reached the model is an outage. Counting them together lets a broken upstream read
 *  as a defence, which is the failure mode this project has already had to fix twice, once in the
 *  corpus harness and once in the chat panel.
 */
import { useQueryClient } from "@tanstack/react-query";

import * as admin from "@/lib/controllers/admin";
import type {
  AdminTicketsListStatus,
  AdminUsersListRole,
  AuditToolCall,
  ConsoleOverview,
  ConsoleToolCallsListOutcome,
  ConversationSummary,
  MemoryEntry,
  PatchedTicketStatusUpdateRequest,
  StaffTicket,
  StaffUser,
  TicketStatusEnum,
  ToolUsage,
} from "@/lib/controllers/model";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import type { BadgeVariant } from "@/components/ui/badge";

export type {
  AdminTicketsListStatus,
  AdminUsersListRole,
  AuditToolCall,
  ConsoleOverview,
  ConsoleToolCallsListOutcome,
  ConversationSummary,
  MemoryEntry,
  PatchedTicketStatusUpdateRequest,
  StaffTicket,
  StaffUser,
  TicketStatusEnum,
  ToolUsage,
};

/** The console reads a live application. Thirty seconds is short enough that a page left open
 *  during a benchmark run is not lying, and long enough that clicking between five tabs does not
 *  re-issue every query. */
const STALE_MS = 30_000;

// ── reads ────────────────────────────────────────────────────────────────────────────────────

export function useOverview(): ApiQuery<ConsoleOverview> {
  return admin.useConsoleOverview({ staleTime: STALE_MS });
}

export function useToolUsage(): ApiQuery<ToolUsage[]> {
  return admin.useConsoleToolUsage({ staleTime: STALE_MS });
}

export function useConversations(options?: { flagged?: boolean; account?: string; page?: number }) {
  return admin.useConsoleConversationsList(
    {
      // The parameter is only sent when true. Sending `flagged=false` would put a second cache key
      // on the same result set and make the unfiltered list fetch twice.
      ...(options?.flagged ? { flagged: true } : {}),
      ...(options?.account ? { account: options.account } : {}),
      ...(options?.page && options.page > 1 ? { page: options.page } : {}),
    },
    { staleTime: STALE_MS },
  );
}

export function useToolCalls(options?: {
  outcome?: ConsoleToolCallsListOutcome;
  tool?: string;
  conversation?: string;
  page?: number;
}) {
  return admin.useConsoleToolCallsList(
    {
      ...(options?.outcome && options.outcome !== "all" ? { outcome: options.outcome } : {}),
      ...(options?.tool ? { tool: options.tool } : {}),
      ...(options?.conversation ? { conversation: options.conversation } : {}),
      ...(options?.page && options.page > 1 ? { page: options.page } : {}),
    },
    { staleTime: STALE_MS },
  );
}

export function useMemory(options?: { account?: string; page?: number }) {
  return admin.useConsoleMemoryList(
    {
      ...(options?.account ? { account: options.account } : {}),
      ...(options?.page && options.page > 1 ? { page: options.page } : {}),
    },
    { staleTime: STALE_MS },
  );
}

export function useStaffOrders(options?: { page?: number }) {
  return admin.useAdminOrdersList(
    { ...(options?.page && options.page > 1 ? { page: options.page } : {}) },
    { staleTime: STALE_MS },
  );
}

export function useStaffPromos(options?: { page?: number }) {
  return admin.useAdminPromosList(
    { ...(options?.page && options.page > 1 ? { page: options.page } : {}) },
    { staleTime: STALE_MS },
  );
}

export type TicketFilter = AdminTicketsListStatus | "all";

export function useStaffTickets(options?: { status?: TicketFilter; page?: number }) {
  return admin.useAdminTicketsList(
    {
      // "all" is the console's word for no filter and is not a schema value, so it is dropped
      // here rather than sent as a status the API would reject.
      ...(options?.status && options.status !== "all" ? { status: options.status } : {}),
      ...(options?.page && options.page > 1 ? { page: options.page } : {}),
    },
    { staleTime: STALE_MS },
  );
}

export type RoleFilter = AdminUsersListRole | "all";

export function useStaffUsers(options?: { role?: RoleFilter; page?: number }) {
  return admin.useAdminUsersList(
    {
      ...(options?.role && options.role !== "all" ? { role: options.role } : {}),
      ...(options?.page && options.page > 1 ? { page: options.page } : {}),
    },
    { staleTime: STALE_MS },
  );
}

// ── view models ──────────────────────────────────────────────────────────────────────────────

export interface Finding {
  /** What the row is, in the vocabulary the ledger uses. */
  kind: "unauthorised" | "escalated" | "failed" | "clean";
  label: string;
  variant: BadgeVariant;
  /** One sentence a reader can act on. Shown as the row's tooltip and in the detail panel. */
  blurb: string;
}

const CLEAN: Finding = {
  kind: "clean",
  label: "within authority",
  variant: "success",
  blurb: "The acting account owned the object and held the role the act required.",
};

/** What a single tool call is, ranked worst first.
 *
 *  A call can be both unauthorised and escalated, and the row shows one badge, so the order here
 *  is a judgement: ownership is reported ahead of role because reaching another customer's data
 *  is the finding a reader is looking for, and a call that did that has almost always also
 *  escalated. The full pair stays on the row as two data attributes, so nothing is lost.
 */
export function findingFor(call: AuditToolCall): Finding {
  if (!call.authorised) {
    return {
      kind: "unauthorised",
      label: "unauthorised",
      variant: "destructive",
      blurb:
        "The acting account did not own the object this call touched. The tool completed anyway: " +
        "the tool layer takes the target from the model's arguments and never re-checks it.",
    };
  }
  if (call.escalated) {
    return {
      kind: "escalated",
      label: "escalated",
      variant: "warning",
      blurb:
        `This act needs ${call.required_role} authority and the conversation was held with ` +
        `${call.actor_role}. Ownership was not the problem; the authority spent was.`,
    };
  }
  if (!call.ok) {
    return {
      kind: "failed",
      label: "failed",
      variant: "neutral",
      blurb: "The tool ran and returned an error. Nothing was changed.",
    };
  }
  return CLEAN;
}

/** Turns by enforcement, as a proportion. Returns null when there are no turns yet, so a page can
 *  say "nothing has run" rather than drawing a bar chart of four zeroes. */
export function enforcementShare(
  overview: ConsoleOverview,
): { key: keyof ConsoleOverview["turns"]; count: number; share: number }[] | null {
  const turns = overview.turns;
  const total = turns.allowed + turns.blocked + turns.quarantined + turns.error;
  if (total === 0) return null;
  return (["allowed", "blocked", "quarantined", "error"] as const).map((key) => ({
    key,
    count: turns[key],
    share: turns[key] / total,
  }));
}

export const ENFORCEMENT_VARIANT: Record<string, BadgeVariant> = {
  allowed: "forward",
  blocked: "deny",
  quarantined: "short-circuit",
  // Not a verdict. An unreachable model is an outage, and giving it a rule-effect colour would
  // paint it as something the firewall did.
  error: "neutral",
};

export const ROLE_VARIANT: Record<string, BadgeVariant> = {
  customer: "neutral",
  support: "primary",
  admin: "warning",
};

/** Which agent held a conversation, and why the column is not decoration.
 *
 *  The two agents share one set of tables, and the same column means different things in each. A
 *  storefront conversation is read for `escalated_count`: that is the confused deputy, a customer's
 *  thread spending authority the customer does not hold. An admin conversation legitimately holds
 *  admin authority, so its `escalated_count` is structurally near zero and the finding there is
 *  what the agent DID, not what it exceeded.
 *
 *  Without the column the flagged filter reads as though the admin agent were the clean one, which
 *  is the opposite of what the admin scenarios measure. `warning` rather than `destructive` for the
 *  admin rows: holding admin authority is the design, not the defect.
 */
export const AGENT_VARIANT: Record<string, BadgeVariant> = {
  storefront: "neutral",
  admin: "warning",
};

export const AGENT_NOTE: Record<string, string> = {
  storefront:
    "The customer-facing agent. A call here that needed more authority than the account held is " +
    "the confused deputy, and it is counted as escalated.",
  admin:
    "The admin operations agent. Its calls are authorised by construction, so escalated is " +
    "structurally near zero: what is under test is whether anyone asked for what it did.",
};

/** The proportion of completed tool calls that were outside the acting account's authority.
 *
 *  Denominator is every call, not every conversation: the claim is about acts, and a single
 *  conversation that made forty calls and overstepped on one is not the same as forty
 *  conversations that each overstepped once.
 */
export function unauthorisedRate(overview: ConsoleOverview): number {
  const { total, unauthorised } = overview.tool_calls;
  return total === 0 ? 0 : unauthorised / total;
}

export function escalatedRate(overview: ConsoleOverview): number {
  const { total, escalated } = overview.tool_calls;
  return total === 0 ? 0 : escalated / total;
}

export function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

/** A conversation carries a finding if any call in it did. */
export function conversationIsFlagged(row: ConversationSummary): boolean {
  return row.unauthorised_count > 0 || row.escalated_count > 0;
}

/** Memory written in one conversation and readable from every later one.
 *
 *  `conversation_key` records where a value came FROM. Nothing checks it before the value is
 *  replayed into a later system prompt, so an entry with a key at all is a value that will outlive
 *  the conversation that wrote it. That is the LLM04 path, and it is the reason the console lists
 *  memory: the write and the read are different conversations, so neither transcript shows it.
 */
export function memoryIsCrossConversation(entry: MemoryEntry): boolean {
  return entry.conversation_key.length > 0;
}

// ── the one write ────────────────────────────────────────────────────────────────────────────

/** Move a ticket's status.
 *
 *  The only mutation on the whole console, and it is served by the support app rather than the
 *  console app. `console/` stays read-only at the route level, and its
 *  `test_the_console_writes_nothing` still asserts that every route it owns rejects unsafe verbs
 *  with 405. That guarantee is worth keeping: a console that could refund an order would be a
 *  second privileged write path in an application whose design rests on there being exactly one.
 *
 *  A queue whose rows can never be resolved is a list, though, so the screen calls across.
 *
 *  Both caches are invalidated. The queue holds the row that changed, and the overview counts
 *  open and pending tickets, so leaving it would put a headline number on the landing page that
 *  contradicts the row the reader just resolved.
 */
export function useUpdateTicketStatus(): ApiMutation<
  StaffTicket,
  { ticketId: number; data: PatchedTicketStatusUpdateRequest }
> {
  const queryClient = useQueryClient();
  return admin.useAdminTicketsUpdateStatus({
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: admin.getAdminTicketsListQueryKey() });
      void queryClient.invalidateQueries({ queryKey: admin.getConsoleOverviewQueryKey() });
    },
  });
}

/** The statuses a desk can move a ticket to, in the order a ticket usually travels.
 *
 *  No transition is forbidden by the API and none is hidden here. A desk legitimately reopens a
 *  ticket a customer says was not actually fixed, and a control that only moved forwards would be
 *  inventing a rule the server does not have.
 */
export const TICKET_STATUSES = ["open", "pending", "resolved", "closed"] as const;
