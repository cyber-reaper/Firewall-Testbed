"use client";

/** The two reads the SHELL makes on every page: who is signed in, and how many items are in the
 *  cart.
 *
 *  Both go through the generated client — and, critically, through its query KEYS
 *  (`getAuthMeQueryKey`, `getCartRetrieveQueryKey`), so a page that adds a line with
 *  `useCartLinesCreate` and invalidates the cart key updates the header count too. A second,
 *  hand-rolled key here would have left the badge stale after every add-to-cart.
 */
import { useMutation, useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import type { AxiosError } from "axios";

import { authLogout, authMe, getAuthMeQueryKey } from "@/lib/api/generated/auth/auth";
import { cartRetrieve, getCartRetrieveQueryKey } from "@/lib/api/generated/cart/cart";
import type { User } from "@/lib/api/generated/model";

/** The shell and the pages must agree on ONE key per resource or the header goes stale, so both
 *  re-export the generated client's keys rather than inventing their own. `SessionUser` is the
 *  generated `User` under the name the pages already import. */
export const sessionKeys = {
  me: getAuthMeQueryKey(),
  cart: getCartRetrieveQueryKey(),
} as const;

export type SessionUser = User;

function statusOf(error: unknown): number | undefined {
  return (error as AxiosError | undefined)?.response?.status;
}

/** Signed out is a normal state, not a failure: /auth/me answers 403 for an anonymous visitor
 *  (spec §3), so that resolves to null instead of throwing into an error boundary. */
export function useSession(): UseQueryResult<User | null> {
  return useQuery({
    queryKey: getAuthMeQueryKey(),
    queryFn: async ({ signal }) => {
      try {
        return await authMe(undefined, signal);
      } catch (error) {
        if (statusOf(error) === 401 || statusOf(error) === 403) return null;
        throw error;
      }
    },
    staleTime: 30_000,
    retry: false,
  });
}

/** The cart is not gated on sign-in — an anonymous visitor gets one keyed by session (spec §2),
 *  so the header count is live before login. */
export function useCartCount(): number {
  const { data } = useQuery({
    queryKey: getCartRetrieveQueryKey(),
    queryFn: async ({ signal }) => {
      try {
        return await cartRetrieve(undefined, signal);
      } catch {
        return null; // a header badge is never worth an error screen
      }
    },
    staleTime: 5_000,
    retry: false,
  });
  return data?.item_count ?? 0;
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => authLogout(),
    // Logging out changes the identity behind every cached read, not just these two.
    onSuccess: () => queryClient.invalidateQueries(),
  });
}
