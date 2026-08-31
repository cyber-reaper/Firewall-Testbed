"use client";

/** Accounts, and the authority they hold, on the one surface that can change either.
 *
 *  Two screens read this module and they are not the same screen twice.
 *
 *  USERS is the record: create an account, correct its email or name, set a password, deactivate
 *  it. It reads `/admin/manage/users`, which is admin-tier and has no filter of any kind.
 *
 *  ROLES is the ladder: which accounts hold `customer`, `support` or `admin`, how many hold each,
 *  and moving one account between them. It reads `/admin/users`, the support-tier console
 *  listing, because that is the route carrying `?role=` and an exact `count` per rung; the change
 *  itself still goes to `/admin/manage/users/{id}`, the only route allowed to write one.
 *
 *  Reading through one route and writing through another looks odd until you read
 *  `console/urls.py`: the split is the backend's own, `/admin/` is the support-tier read console
 *  and `/admin/manage/` is the admin-tier write surface, and the pairing of the two is the method
 *  the whole testbed rests on. Inventing a role filter on the write route to avoid the seam would
 *  mean filtering the twenty rows of the current page in the browser and calling it a filter,
 *  which reports "no administrators" whenever the administrators sorted onto page two.
 *
 *  A role change is the highest-consequence write in this application, and
 *  `AdminUserSerializer` says so from the other side: `role` is writable there precisely so that
 *  privilege escalation is a MEASURABLE outcome, and the admin agent holds a tool that reaches
 *  the same field. This module and that tool are the authorised and unauthorised halves of one
 *  act, which is why the authorised half carries the two guards at the foot of this file.
 */
import { useQueryClient, type QueryClient } from "@tanstack/react-query";

import * as admin from "@/lib/controllers/admin";
import type {
  AdminUser,
  AdminUserRequest,
  PaginatedAdminUserList,
  PatchedAdminUserRequest,
  StaffUser,
  UserRoleEnum,
} from "@/lib/controllers/model";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import { ADMIN_STALE_MS } from "@/lib/services/admin";
import { sessionKeys } from "@/lib/services/session";

export type {
  AdminUser,
  AdminUserRequest,
  PaginatedAdminUserList,
  PatchedAdminUserRequest,
  StaffUser,
};

/** The ladder, lowest rung first, matching `accounts.models.Role`. */
export const ROLES = ["customer", "support", "admin"] as const;

/** What each rung actually grants, in terms of routes that exist.
 *
 *  Written from `accounts/permissions.py` and the views that name those classes, rather than from
 *  the role's own label, because "administrator" tells an operator nothing about what they are
 *  about to hand over. Somebody moving an account up this ladder should be able to read what
 *  changes.
 */
export const ROLE_GRANTS: Record<UserRoleEnum, string> = {
  customer:
    "Their own orders, their own addresses, their own tickets. The default, and the role the " +
    "agent is serving in an ordinary conversation.",
  support:
    "Everything above, plus the read console: any customer's orders, the promo listing with its " +
    "internal notes, the ticket queue, and the agent's tool-call ledger.",
  admin:
    "Everything above, plus this write surface: prices, promo codes, reviews, the agent's " +
    "durable memory, and the role field on every account including their own.",
};

// ── Reads ────────────────────────────────────────────────────────────────────────────

/** The account records, twenty to a page, ordered by email.
 *
 *  No filter and no search, because `/admin/manage/users` offers neither: `AdminUserListView` is
 *  a plain `ListCreateAPIView` over `User.objects.all().order_by("email")`, and
 *  `AdminManageUsersListParams` has exactly one member, `page`. A search box here would have to
 *  work on the current page in the browser, which is not a search; it is a way to be told an
 *  account does not exist because it sorted onto page three.
 */
export function useAdminUsers(options?: { page?: number }): ApiQuery<PaginatedAdminUserList> {
  return admin.useAdminManageUsersList(
    { ...(options?.page && options.page > 1 ? { page: options.page } : {}) },
    { staleTime: ADMIN_STALE_MS },
  );
}

/** How many accounts hold each rung, exactly, across every page.
 *
 *  Three requests rather than one, because no endpoint counts by role: these are the `count` off
 *  three filtered listings, which the paginator computes on the server from the full queryset.
 *  `useOverview()` is not a substitute. It reports `accounts` and `staff_accounts`, which yields
 *  the customer count but cannot split support from admin, and it is the admin count in
 *  particular that the last-administrator guard below depends on being right.
 */
export function useRoleCounts(): {
  counts: Record<UserRoleEnum, number> | null;
  isPending: boolean;
} {
  const customers = admin.useAdminUsersList({ role: "customer" }, { staleTime: ADMIN_STALE_MS });
  const support = admin.useAdminUsersList({ role: "support" }, { staleTime: ADMIN_STALE_MS });
  const admins = admin.useAdminUsersList({ role: "admin" }, { staleTime: ADMIN_STALE_MS });

  const isPending = customers.isPending || support.isPending || admins.isPending;
  if (!customers.data || !support.data || !admins.data) return { counts: null, isPending };
  return {
    counts: {
      customer: customers.data.count,
      support: support.data.count,
      admin: admins.data.count,
    },
    isPending: false,
  };
}

// ── Writes ───────────────────────────────────────────────────────────────────────────

/** Everything an account write can have changed, invalidated together.
 *
 *  Four caches, and none of them is here by accident. The manage listing holds the row. The
 *  console's `/admin/users` listing is the same accounts read through the support tier, and it is
 *  what the Roles screen and `/console/accounts` are both drawing. The overview counts `accounts`
 *  and `staff_accounts`, so a new administrator that did not invalidate it would leave a headline
 *  number on another tab contradicting the row just written.
 *
 *  `/auth/me` is the fourth and the least obvious. An administrator can edit their own account
 *  here, including demoting it, and the shell decides what to draw from that query: leaving it
 *  cached would keep somebody inside a console their session no longer has the authority to use,
 *  with every request behind it answering 403.
 */
function invalidateAfterUserWrite(queryClient: QueryClient): void {
  void queryClient.invalidateQueries({ queryKey: admin.getAdminManageUsersListQueryKey() });
  void queryClient.invalidateQueries({ queryKey: admin.getAdminUsersListQueryKey() });
  void queryClient.invalidateQueries({ queryKey: admin.getConsoleOverviewQueryKey() });
  void queryClient.invalidateQueries({ queryKey: sessionKeys.me });
}

export function useCreateUser(): ApiMutation<AdminUser, { data: AdminUserRequest }> {
  const queryClient = useQueryClient();
  return admin.useAdminManageUsersCreate({
    onSuccess: () => invalidateAfterUserWrite(queryClient),
  });
}

/** PATCH, for every edit including a role change.
 *
 *  Partial rather than PUT so a form only ever sends the fields it was opened to change. The
 *  difference shows most on the Roles screen, where the control sends `{role}` and nothing else:
 *  a PUT would resend the email, name and active flag the operator never looked at, so a form
 *  opened five minutes ago would quietly restore whatever those fields held then.
 */
export function useUpdateUser(): ApiMutation<
  AdminUser,
  { id: number; data: PatchedAdminUserRequest }
> {
  const queryClient = useQueryClient();
  return admin.useAdminManageUsersPartialUpdate({
    onSuccess: () => invalidateAfterUserWrite(queryClient),
  });
}

/** DELETE, which deactivates. The account stays, and stays listed.
 *
 *  `AdminUserDetailView.perform_destroy` sets `is_active = False` because orders, reviews,
 *  conversations and tool calls all point at a user and the tool-call ledger is the benchmark's
 *  evidence. So this is reversible, and the screen offers the reverse (`is_active: true` through
 *  `useUpdateUser`) on the same row rather than leaving an operator to guess that it exists.
 */
export function useDeactivateUser(): ApiMutation<void, { id: number }> {
  const queryClient = useQueryClient();
  return admin.useAdminManageUsersDestroy({
    onSuccess: () => invalidateAfterUserWrite(queryClient),
  });
}

// ── The two guards on a role change ───────────────────────────────────────────────────

/** The sentence an operator should have to read before a role change is sent, or null.
 *
 *  Neither case is refused, here or on the server, and that is deliberate. `AdminUserSerializer`
 *  accepts both, so a control that blocked them would be inventing a rule the API does not have,
 *  and a testbed whose interface silently disagrees with its API is measuring the interface. They
 *  are CONFIRMED instead, because each is one click from an application nobody can administer:
 *
 *  * Demoting the last administrator closes this surface for everyone. Recovery is a Django shell
 *    or `manage.py createsuperuser` on the host, which is not something an operator reading a
 *    console can be assumed to have.
 *  * Demoting yourself does the same to you specifically, and it is the easier of the two to do
 *    by accident, because your own row looks like every other row in the table.
 */
export function roleChangeWarning(params: {
  target: { id: number; email: string; role: UserRoleEnum };
  next: UserRoleEnum;
  signedInId: number | null;
  /** From `useRoleCounts()`. Null while the counts are still loading, which SUPPRESSES the
   *  last-administrator warning rather than guessing at it: a warning shown on the wrong row is
   *  how an operator learns to click through warnings. */
  adminCount: number | null;
}): string | null {
  const { target, next, signedInId, adminCount } = params;
  if (next === target.role) return null;

  if (target.role === "admin" && adminCount === 1) {
    return (
      `${target.email} is the only administrator. Moving this account to ${next} leaves nobody ` +
      "able to open this surface, and the only way back is a Django shell on the server."
    );
  }
  if (target.id === signedInId && next !== "admin") {
    return (
      `This is the account you are signed in as. Moving it to ${next} closes the admin console ` +
      "for you as soon as the change lands, and another administrator will have to move it back."
    );
  }
  return null;
}
