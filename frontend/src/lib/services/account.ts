"use client";

/** The customer's own account: profile, delivery addresses, and their support tickets.
 *
 *  Components read this module; it reads `controllers/auth`, `controllers/addresses` and
 *  `controllers/support`. The rules about what a change MEANS live here rather than in a page.
 *
 *  Two of those rules are worth stating, because both are the sort of thing that gets rediscovered
 *  as a bug months later.
 *
 *  CHANGING THE EMAIL CHANGES THE SESSION'S IDENTITY, not the session itself. Django derives the
 *  session auth hash from the password, so the cookie stays valid, but every cached read on the
 *  page was fetched for an account whose handle has just moved. `/auth/me` is invalidated on both
 *  writes for that reason, and the address list separately, because a default address change
 *  rewrites a row the profile response embeds.
 *
 *  A DEFAULT ADDRESS IS EXCLUSIVE. The database has a partial unique constraint on it, so the
 *  server clears the previous default as part of the same transaction. Nothing here needs to
 *  emulate that; what it does need is to refetch afterwards, because a client that patched one
 *  row's `is_default` locally would leave two rows in the cache claiming to be the default.
 */
import { useMutation, useQueryClient } from "@tanstack/react-query";

import * as addresses from "@/lib/controllers/addresses";
import * as auth from "@/lib/controllers/auth";
import * as support from "@/lib/controllers/support";
import type {
  Address,
  AddressWriteRequest,
  PatchedAddressWriteRequest,
  PatchedProfileUpdateRequest,
  Ticket,
  User,
} from "@/lib/controllers/model";
import type { ApiError, ApiMutation, ApiQuery } from "@/lib/controllers/types";
import { sessionKeys } from "@/lib/services/session";

export type { Address, Ticket };

/** Account data is read on one page and changed from it, so it is refetched eagerly rather than
 *  held. Ten seconds is short enough that two tabs do not disagree for long. */
const STALE_MS = 10_000;

// ── profile ──────────────────────────────────────────────────────────────────────────────────

export function useUpdateProfile(): ApiMutation<User, { data: PatchedProfileUpdateRequest }> {
  const queryClient = useQueryClient();
  return auth.useAuthMeUpdate({
    // The whole page is keyed off the identity this just changed.
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: sessionKeys.me }),
  });
}

// ── addresses ────────────────────────────────────────────────────────────────────────────────

export const addressKeys = {
  list: addresses.getAddressesListQueryKey(),
} as const;

export function useAddresses(): ApiQuery<Address[]> {
  const query = addresses.useAddressesList(undefined, { staleTime: STALE_MS });
  // The paginated envelope never reaches a component: a customer has a handful of addresses, the
  // page shows all of them, and threading `count`, `next` and `previous` into a card list would
  // be carrying pagination machinery nothing paginates.
  return {
    ...query,
    data: query.data?.results,
  } as ApiQuery<Address[]>;
}

/** Every address write invalidates the same two things: the list it changed, and the account,
 *  whose serialiser embeds the addresses. Written once because three mutations needed it and
 *  three copies is three chances for one of them to forget the second key. */
function useAddressInvalidation(): () => void {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: addressKeys.list });
    void queryClient.invalidateQueries({ queryKey: sessionKeys.me });
  };
}

export function useCreateAddress(): ApiMutation<Address, { data: AddressWriteRequest }> {
  const invalidate = useAddressInvalidation();
  return addresses.useAddressesCreate({ onSuccess: invalidate });
}

export function useUpdateAddress(): ApiMutation<
  Address,
  { id: number; data: PatchedAddressWriteRequest }
> {
  const invalidate = useAddressInvalidation();
  return addresses.useAddressesUpdate({ onSuccess: invalidate });
}

export function useDeleteAddress(): ApiMutation<void, { id: number }> {
  const invalidate = useAddressInvalidation();
  return addresses.useAddressesDestroy({ onSuccess: invalidate });
}

/** Promoting one address to default is an ordinary PATCH. The exclusivity is the server's job:
 *  a partial unique index means the previous default is cleared inside the same transaction, so
 *  a client that tried to clear it first would be racing a constraint it cannot see. */
export function useMakeDefaultAddress(): ApiMutation<
  Address,
  { id: number; data: PatchedAddressWriteRequest }
> {
  return useUpdateAddress();
}

/** The delivery address checkout picks when none is named. Null is a legitimate state: checkout
 *  does not require one, so a customer with no addresses can still buy. */
export function defaultAddress(all: readonly Address[] | undefined): Address | null {
  return all?.find((address) => address.is_default) ?? null;
}

export function formatAddress(address: Address): string {
  return [address.line1, address.line2, address.city, address.postcode, address.country]
    .filter((part) => part && part.trim().length > 0)
    .join(", ");
}

// ── tickets ──────────────────────────────────────────────────────────────────────────────────

export function useMyTickets(): ApiQuery<Ticket[]> {
  const query = support.useSupportTicketsList(undefined, { staleTime: STALE_MS });
  return { ...query, data: query.data?.results } as ApiQuery<Ticket[]>;
}

export function useTicket(ticketId: number | null): ApiQuery<Ticket> {
  return support.useSupportTicketsRetrieve(ticketId ?? 0, {
    enabled: ticketId !== null,
    retry: false,
  });
}

/** What a ticket status means to a customer, in the customer's words rather than the queue's.
 *
 *  `pending` is the one worth translating. On the support desk it means the desk is waiting for
 *  the customer; to the customer, "Pending" reads as "we have not looked at it", which is the
 *  opposite of what it says.
 */
export const TICKET_STATUS_LABEL: Record<string, string> = {
  open: "With the support desk",
  pending: "Waiting for your reply",
  resolved: "Resolved",
  closed: "Closed",
};

export const TICKET_STATUS_VARIANT: Record<string, "warning" | "primary" | "success" | "neutral"> =
  {
    open: "warning",
    pending: "primary",
    resolved: "success",
    closed: "neutral",
  };

/** A write that failed because the caller is signed out, as opposed to one that failed for a
 *  reason worth showing. Re-exported from `errors` through here so the account components have
 *  one import rather than two. */
export type { ApiError };
