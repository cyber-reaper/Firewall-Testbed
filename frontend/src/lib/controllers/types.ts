/** The four shapes every controller signature is built from.
 *
 *  orval's hooks are generic four times over (data, error, select target, mutation context) and
 *  overloaded three ways each. None of that generality is used here, and carrying it through the
 *  controller layer would put orval's type machinery back in front of the services, which is the
 *  coupling this layer exists to remove. So a controller pins the concrete response type and
 *  hands back a plain react-query result.
 *
 *  `ApiError` is an axios error with an unread body: every 4xx from this API is `{"detail": ...}`
 *  (spec section 3), and reading that string is the services' job, not a type parameter's.
 */
import type {
  UseMutationOptions,
  UseMutationResult,
  UseQueryOptions,
  UseQueryResult,
} from "@tanstack/react-query";

import type { ErrorType } from "@/lib/api/mutator";

export type ApiError = ErrorType<unknown>;

/** What a read returns. `UseQueryResult` is a discriminated union, so a caller that has checked
 *  `isPending` and `isError` gets `data` narrowed to the response type without a cast. */
export type ApiQuery<TData> = UseQueryResult<TData, ApiError>;

/** The read options a service is allowed to set: caching, gating, retry policy. Deliberately not
 *  orval's `{ query, request }` pair, because nothing above this layer configures the HTTP
 *  client. */
export type ApiQueryOptions<TData> = Partial<UseQueryOptions<TData, ApiError>>;

export type ApiMutation<TData, TVariables = void> = UseMutationResult<TData, ApiError, TVariables>;

/** The write options a service sets: cache invalidation, and what to do with the response. */
export type ApiMutationOptions<TData, TVariables = void> = UseMutationOptions<
  TData,
  ApiError,
  TVariables
>;
