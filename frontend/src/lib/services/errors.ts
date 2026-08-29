/** What the pages are allowed to know about a failed request.
 *
 *  Every 4xx from this API is `{"detail": ...}` (spec section 3) and every request goes out
 *  through the same axios instance, so there is exactly one error shape to read. Components read
 *  it through these three functions rather than casting `unknown` at each call site, which is how
 *  three copies of `(error as { response?: { status?: number } }).response?.status` ended up in
 *  three different files.
 */
import { errorDetail } from "@/lib/api/mutator";

/** The server's own sentence, or `fallback` when the request never produced one (an offline
 *  backend, a network error, an aborted request). */
export function apiErrorMessage(error: unknown, fallback?: string): string {
  return fallback === undefined ? errorDetail(error) : errorDetail(error, fallback);
}

/** The HTTP status, or undefined when the request never reached a response. */
export function apiErrorStatus(error: unknown): number | undefined {
  return (error as { response?: { status?: number } } | undefined)?.response?.status;
}

/** 404 is a load-bearing answer in this API, not just a miss: a foreign order and a conversation
 *  key from another session both answer 404 so that the endpoint cannot be used to test whether
 *  the object exists. Pages have to tell that case apart from a server that fell over. */
export function isNotFound(error: unknown): boolean {
  return apiErrorStatus(error) === 404;
}

/** Signed out, or signed in without the right. `/auth/me` answers 403 to an anonymous visitor. */
export function isUnauthenticated(error: unknown): boolean {
  const status = apiErrorStatus(error);
  return status === 401 || status === 403;
}
