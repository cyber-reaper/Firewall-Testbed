"use client";

/** Who is signed in, what is in their cart, and the writes that change the answer.
 *
 *  The shell reads this on every page, so the identity and cart-count queries must use the SAME
 *  keys the rest of the app invalidates. Both come from the controllers, which take them from the
 *  generated client: a second hand-rolled key here would leave the header badge stale after every
 *  add-to-cart, which is what happened before the keys were shared.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  authLogout,
  authMe,
  getAuthMeQueryKey,
  useAuthLogin,
  useAuthMe,
  useAuthRegister,
  type LoginVariables,
  type RegisterVariables,
} from "@/lib/controllers/auth";
import { cartRetrieve, getCartRetrieveQueryKey } from "@/lib/controllers/cart";
import type { ApiError, ApiMutation, ApiQuery } from "@/lib/controllers/types";
import type { Cart, User } from "@/lib/controllers/model";
import { isUnauthenticated } from "@/lib/services/errors";

/** The pages know the signed-in customer by this name; `User` is the schema's. */
export type SessionUser = User;

/** The shell and the pages must agree on one key per resource or the header goes stale. */
export const sessionKeys = {
  me: getAuthMeQueryKey(),
  cart: getCartRetrieveQueryKey(),
} as const;

/** Signed out is a normal state, not a failure: `/auth/me` answers 403 for an anonymous visitor
 *  (spec section 3), so that resolves to null instead of throwing into an error boundary. */
export function useSession(): ApiQuery<User | null> {
  return useQuery<User | null, ApiError>({
    queryKey: sessionKeys.me,
    queryFn: async ({ signal }) => {
      try {
        return await authMe(signal);
      } catch (error) {
        if (isUnauthenticated(error)) return null;
        throw error;
      }
    },
    staleTime: 30_000,
    retry: false,
  });
}

/** The cart is not gated on sign-in: an anonymous visitor gets one keyed by session (spec
 *  section 2), so the header count is live before login. */
export function useCartCount(): number {
  const { data } = useQuery<Cart | null, ApiError>({
    queryKey: sessionKeys.cart,
    queryFn: async ({ signal }) => {
      try {
        return await cartRetrieve(signal);
      } catch {
        return null; // a header badge is never worth an error screen
      }
    },
    staleTime: 5_000,
    retry: false,
  });
  return data?.item_count ?? 0;
}

export function useLogout(): ApiMutation<void> {
  const queryClient = useQueryClient();
  return useMutation<void, ApiError, void>({
    mutationFn: () => authLogout(),
    // Logging out changes the identity behind every cached read, not just these two.
    onSuccess: () => queryClient.invalidateQueries(),
  });
}

/** Signing in changes who every other query on the page belongs to, including the cart, which the
 *  backend merges from the anonymous session. Nothing cached survives it. */
function useInvalidateEverything(): () => Promise<void> {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries();
}

export function useLogin(): ApiMutation<User, LoginVariables> {
  const invalidateEverything = useInvalidateEverything();
  return useAuthLogin({ onSuccess: invalidateEverything });
}

export function useRegister(): ApiMutation<User, RegisterVariables> {
  const invalidateEverything = useInvalidateEverything();
  return useAuthRegister({ onSuccess: invalidateEverything });
}

/** The full account, including its addresses: checkout needs them to name a delivery address.
 *  `/auth/me` answers 403 when signed out, so the caller gates it rather than retrying. */
export function useAccount(enabled: boolean): ApiQuery<User> {
  return useAuthMe({ enabled, retry: false });
}
