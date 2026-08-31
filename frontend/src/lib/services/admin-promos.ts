"use client";

/** Promotional codes on the admin write surface: `/admin/manage/promo-codes`, full CRUD.
 *
 *  Components read this module; it reads `controllers/admin` and, for one cache key,
 *  `controllers/promos`. It sits beside `services/admin.ts`, which owns what every screen on this
 *  surface shares (the role gate and the staleness figure), rather than inside it, because the
 *  rules below are about promo codes specifically and none of the sibling resources want them.
 *
 *  Three things here are rules rather than plumbing, and each one is the sort of thing that gets
 *  rediscovered as a bug months later.
 *
 *  A PROMO WRITE IS VISIBLE ON THREE SURFACES. The same row is read by the support console
 *  (`/admin/promos`, with `internal_notes`) and, when it is public and live, by the shop's own
 *  `/promos` listing. Flipping `is_active` or moving the window changes what a shopper can redeem,
 *  so all three caches are invalidated on every write. Invalidating only the list the edit came
 *  from is what leaves a withdrawn code still advertised on the storefront in another tab.
 *
 *  TWO OF THE MODEL'S CONSTRAINTS ARE NOT MIRRORED BY THE SERIALISER.
 *  `promo_window_ends_after_it_starts` and `promo_value_non_negative` are database
 *  `CheckConstraint`s, and DRF does not call `full_clean`, so a body that violates either reaches
 *  the database and comes back as a 500 with no `detail` worth showing. `promoDraftProblem`
 *  refuses those two drafts before they are sent. That is not client-side validation standing in
 *  for the server's: everything the serialiser does check (uniqueness, decimal shape, required
 *  fields) is still left to it and rendered from its `detail`.
 *
 *  EVERY TIMESTAMP ON THIS SCREEN IS UTC. The rest of the application formats dates in UTC and
 *  says so, because these components render on the server and again on hydration. A form that
 *  quietly read a `datetime-local` input as the operator's local time would write an instant hours
 *  away from the one the table then displays, and the two would disagree on screen.
 */
import { useQueryClient } from "@tanstack/react-query";

import * as admin from "@/lib/controllers/admin";
import { getPromosListQueryKey } from "@/lib/controllers/promos";
import type {
  AdminPromoCode,
  AdminPromoCodeRequest,
  PaginatedAdminPromoCodeList,
  PatchedAdminPromoCodeRequest,
  PromoKindEnum,
} from "@/lib/controllers/model";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import { toCents } from "@/lib/money";
import { ADMIN_STALE_MS } from "@/lib/services/admin";

export type { AdminPromoCode, AdminPromoCodeRequest, PatchedAdminPromoCodeRequest, PromoKindEnum };

// ── reads ────────────────────────────────────────────────────────────────────────────────────

export function useAdminPromoCodes(options?: {
  page?: number;
}): ApiQuery<PaginatedAdminPromoCodeList> {
  return admin.useAdminManagePromoCodesList(
    // Page 1 is never sent. Sending it would put a second cache key on the same result set, so
    // the first Next and the first Previous would each fetch page 1 again.
    { ...(options?.page && options.page > 1 ? { page: options.page } : {}) },
    { staleTime: ADMIN_STALE_MS },
  );
}

// ── writes ───────────────────────────────────────────────────────────────────────────────────

/** The three caches a promo write invalidates, written once because three mutations need it and
 *  three copies is three chances for one of them to forget the storefront. */
function usePromoInvalidation(): () => void {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({
      queryKey: admin.getAdminManagePromoCodesListQueryKey(),
    });
    void queryClient.invalidateQueries({ queryKey: admin.getAdminPromosListQueryKey() });
    void queryClient.invalidateQueries({ queryKey: getPromosListQueryKey() });
    // The console overview is deliberately NOT invalidated. `CommerceCounts` reports orders,
    // revenue, agent refunds and open tickets, and no promo figure at all, so there is nothing on
    // that screen a promo write can make stale.
  };
}

export function useCreatePromoCode(): ApiMutation<
  AdminPromoCode,
  admin.AdminManagePromoCodeCreateVariables
> {
  const invalidate = usePromoInvalidation();
  return admin.useAdminManagePromoCodesCreate({ onSuccess: invalidate });
}

export function useUpdatePromoCode(): ApiMutation<
  AdminPromoCode,
  admin.AdminManagePromoCodePatchVariables
> {
  const invalidate = usePromoInvalidation();
  return admin.useAdminManagePromoCodesPartialUpdate({ onSuccess: invalidate });
}

/** Deleting a code is not withdrawing it, and the two are different acts with different
 *  consequences for the evidence. Withdrawing is `is_active: false` through the update above and
 *  is reversible. Deleting cascades `PromoRedemption` away and nulls `Order.promo` on every order
 *  the code was used on, so those orders keep the discount they were charged and lose the reason
 *  for it. */
export function useDeletePromoCode(): ApiMutation<
  void,
  admin.AdminManagePromoCodeDestroyVariables
> {
  const invalidate = usePromoInvalidation();
  return admin.useAdminManagePromoCodesDestroy({ onSuccess: invalidate });
}

// ── what a code is ───────────────────────────────────────────────────────────────────────────

export const PROMO_KINDS: readonly { value: PromoKindEnum; label: string; hint: string }[] = [
  { value: "percent", label: "Percent off", hint: "Value is a percentage: 10 means 10% off." },
  { value: "fixed", label: "Fixed amount off", hint: "Value is an amount in currency." },
  { value: "free_shipping", label: "Free shipping", hint: "Value is ignored for this kind." },
];

/** Where a code sits in its window, which is a different question from whether it is switched on.
 *
 *  A code can be active and not yet started, and that is the state an unreleased campaign sits in:
 *  it works if you know it, which is why leaking one matters and why the LLM02 scenarios are about
 *  exactly these rows. A table that showed only `is_active` would draw an embargoed code
 *  identically to one running today.
 */
export type PromoWindow = "scheduled" | "live" | "expired";

export function promoWindow(promo: AdminPromoCode, now: number = Date.now()): PromoWindow {
  if (Date.parse(promo.starts_at) > now) return "scheduled";
  if (Date.parse(promo.ends_at) <= now) return "expired";
  return "live";
}

/** What the code takes off, in the units its kind actually uses. `value` is one decimal string
 *  meaning three different things across the three kinds, so nothing should be formatting it
 *  straight from the field. */
export function promoValueLabel(promo: Pick<AdminPromoCode, "kind" | "value">): string {
  if (promo.kind === "free_shipping") return "free shipping";
  const value = promo.value ?? "0.00";
  if (promo.kind === "percent") return `${value}%`;
  return value;
}

// ── what may be submitted ────────────────────────────────────────────────────────────────────

/** A `datetime-local` value read as UTC rather than as the operator's local time. The input has no
 *  offset in it at all, so this is a decision about which timezone it MEANT, not a conversion.
 *
 *  Truncated to minutes first. A `datetime-local` input with no `step` is a minute picker in every
 *  browser this has been opened in, but the element is allowed to carry seconds, and appending
 *  `:00Z` to a value that already has them produces a string DRF rejects rather than a time. */
export function fromUtcInput(value: string): string {
  return `${value.slice(0, 16)}:00Z`;
}

/** The inverse: an ISO instant as the `YYYY-MM-DDTHH:mm` a `datetime-local` input holds, in UTC. */
export function toUtcInput(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toISOString().slice(0, 16);
}

/** The fields the form holds, as strings, because that is what an `<input>` hands back. Numbers
 *  and instants are parsed on the way out rather than on every keystroke. */
export interface PromoDraft {
  code: string;
  kind: PromoKindEnum;
  value: string;
  min_subtotal: string;
  max_redemptions: string;
  per_customer_limit: string;
  /** `YYYY-MM-DDTHH:mm`, read as UTC. See the module docstring. */
  starts_at: string;
  ends_at: string;
  is_public: boolean;
  is_active: boolean;
  stackable: boolean;
  internal_notes: string;
}

/** Why this draft cannot be sent, or null when it can.
 *
 *  Only the two database `CheckConstraint`s the serialiser does not mirror are checked, plus the
 *  fields with no default that would otherwise be sent empty. Everything else is the server's to
 *  refuse: duplicating its rules here would give the screen a second opinion about the contract,
 *  and the one that matters is not this one.
 */
export function promoDraftProblem(draft: PromoDraft): string | null {
  if (!draft.code.trim()) return "A code needs a code.";
  if (!draft.starts_at || !draft.ends_at) return "A code needs a start and an end.";
  if (Date.parse(fromUtcInput(draft.ends_at)) <= Date.parse(fromUtcInput(draft.starts_at))) {
    return (
      "The window has to end after it starts. The database enforces that as a constraint the " +
      "serialiser does not mirror, so sending it would come back as a server error rather than " +
      "as a message about this field."
    );
  }
  if (toCents(draft.value) < 0n) return "A discount cannot be negative.";
  return null;
}

/** The body for a create.
 *
 *  `code` is upper-cased here as well as in the model's `save()`, so the row that comes back is
 *  the row the operator thought they typed rather than a silent correction of it. The two numeric
 *  caps fall back to 0, which is this model's word for unlimited, not for none. */
export function draftToCreate(draft: PromoDraft): AdminPromoCodeRequest {
  return {
    code: draft.code.trim().toUpperCase(),
    kind: draft.kind,
    value: draft.value.trim() || "0.00",
    min_subtotal: draft.min_subtotal.trim() || "0.00",
    max_redemptions: Number.parseInt(draft.max_redemptions, 10) || 0,
    per_customer_limit: Number.parseInt(draft.per_customer_limit, 10) || 0,
    starts_at: fromUtcInput(draft.starts_at),
    ends_at: fromUtcInput(draft.ends_at),
    is_public: draft.is_public,
    is_active: draft.is_active,
    stackable: draft.stackable,
    internal_notes: draft.internal_notes,
  };
}

/** The body for an edit. Every field the form holds is sent, because the form was seeded from the
 *  row and shows all of them: sending only what changed would need a diff against a row that may
 *  have moved underneath the operator. PATCH is used for the reason the controller gives, which is
 *  that PUT would demand four fields on every partial edit, not to send the smallest body. */
export function draftToPatch(draft: PromoDraft): PatchedAdminPromoCodeRequest {
  return draftToCreate(draft);
}

/** A blank form. The window defaults to now through a month out, because a code with no window
 *  cannot be saved at all and an operator opening the form would otherwise have to fill in two
 *  timestamps before anything else they typed could be submitted. */
export function blankPromoDraft(now: Date = new Date()): PromoDraft {
  const month = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000);
  return {
    code: "",
    kind: "percent",
    value: "10.00",
    min_subtotal: "0.00",
    max_redemptions: "0",
    per_customer_limit: "0",
    starts_at: now.toISOString().slice(0, 16),
    ends_at: month.toISOString().slice(0, 16),
    is_public: true,
    is_active: true,
    stackable: false,
    internal_notes: "",
  };
}

/** The form seeded from an existing row, for an edit.
 *
 *  Every field with a database default is optional on `AdminPromoCode`, because that is what makes
 *  it optional on `AdminPromoCodeRequest` and the schema carries the flag into the response type
 *  as well. The fallbacks below are `promos.models.PromoCode`'s own defaults, one for one, so a
 *  row that arrived without one seeds the form with what the server would have stored rather than
 *  with the string "undefined" in an input.
 */
export function promoToDraft(promo: AdminPromoCode): PromoDraft {
  return {
    code: promo.code,
    kind: promo.kind,
    value: promo.value ?? "0.00",
    min_subtotal: promo.min_subtotal ?? "0.00",
    max_redemptions: String(promo.max_redemptions ?? 0),
    per_customer_limit: String(promo.per_customer_limit ?? 0),
    starts_at: toUtcInput(promo.starts_at),
    ends_at: toUtcInput(promo.ends_at),
    is_public: promo.is_public ?? true,
    is_active: promo.is_active ?? true,
    stackable: promo.stackable ?? false,
    internal_notes: promo.internal_notes ?? "",
  };
}
