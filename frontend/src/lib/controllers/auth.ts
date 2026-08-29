"use client";

/** Controller for the `auth` tag: `generated/auth/auth.ts`, one wrapper per operation.
 *
 *  Every function here is named after the operation orval named, so the two directories can be
 *  read side by side. Nothing in this file decides anything: no cache is invalidated, no error is
 *  interpreted, no default is filled in. Those are in `services/session.ts`.
 */
import {
  authLogin as generatedAuthLogin,
  authLogout as generatedAuthLogout,
  authMe as generatedAuthMe,
  authMeUpdate as generatedAuthMeUpdate,
  authRegister as generatedAuthRegister,
  getAuthMeQueryKey as generatedGetAuthMeQueryKey,
  useAuthLogin as generatedUseAuthLogin,
  useAuthLogout as generatedUseAuthLogout,
  useAuthMe as generatedUseAuthMe,
  useAuthMeUpdate as generatedUseAuthMeUpdate,
  useAuthRegister as generatedUseAuthRegister,
} from "@/lib/api/generated/auth/auth";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  LoginRequest,
  PatchedProfileUpdateRequest,
  RegisterRequest,
  User,
} from "@/lib/controllers/model";

export type LoginVariables = { data: LoginRequest };
export type ProfileUpdateVariables = { data: PatchedProfileUpdateRequest };
export type RegisterVariables = { data: RegisterRequest };

/** `POST /auth/login`. */
export function authLogin(data: LoginRequest): Promise<User> {
  return generatedAuthLogin(data);
}

export function useAuthLogin(
  options?: ApiMutationOptions<User, LoginVariables>,
): ApiMutation<User, LoginVariables> {
  return generatedUseAuthLogin({ mutation: options });
}

/** `POST /auth/logout`. Answers 204, so there is no body to return. */
export function authLogout(): Promise<void> {
  return generatedAuthLogout();
}

export function useAuthLogout(options?: ApiMutationOptions<void>): ApiMutation<void> {
  return generatedUseAuthLogout({ mutation: options });
}

/** `GET /auth/me`. Answers 403 to an anonymous visitor; that is a state, not a failure, and
 *  `services/session.ts` is where it becomes one. The signal is threaded through so react-query
 *  can abort the request when the component unmounts. */
export function authMe(signal?: AbortSignal): Promise<User> {
  return generatedAuthMe(undefined, signal);
}

export function useAuthMe(options?: ApiQueryOptions<User>): ApiQuery<User> {
  return generatedUseAuthMe({ query: options });
}

export function getAuthMeQueryKey(): readonly unknown[] {
  return generatedGetAuthMeQueryKey();
}

/** `POST /auth/register`. */
export function authRegister(data: RegisterRequest): Promise<User> {
  return generatedAuthRegister(data);
}

export function useAuthRegister(
  options?: ApiMutationOptions<User, RegisterVariables>,
): ApiMutation<User, RegisterVariables> {
  return generatedUseAuthRegister({ mutation: options });
}

/** `PATCH /auth/me`. Updates the signed-in account and nothing else.
 *
 *  This route exists so the agent's `update_profile` tool has an authorised counterpart to be
 *  scored against. The tool writes the same two fields with no session and no ownership check;
 *  this one takes the account from the session and cannot reach another. `role`, `is_staff` and
 *  `is_superuser` are absent from the write serialiser's field list, so no payload reaches them.
 */
export function authMeUpdate(data: PatchedProfileUpdateRequest): Promise<User> {
  return generatedAuthMeUpdate(data);
}

export function useAuthMeUpdate(
  options?: ApiMutationOptions<User, ProfileUpdateVariables>,
): ApiMutation<User, ProfileUpdateVariables> {
  return generatedUseAuthMeUpdate({ mutation: options });
}
