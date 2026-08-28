/** The single HTTP client every generated hook goes through.
 *
 *  Django authenticates the storefront with a session cookie and guards unsafe verbs with the
 *  double-submit CSRF token, so two things have to be true of every request orval emits:
 *  cookies are sent cross-origin (`withCredentials`), and unsafe methods echo the `csrftoken`
 *  cookie back in `X-CSRFToken` (the backend's `CSRF_HEADER_NAME`). Both live here rather than in
 *  call sites, because a generated client has no call sites to edit.
 */
import Axios, { type AxiosError, type AxiosRequestConfig } from "axios";

/** Must be an origin the backend lists in CORS_ALLOWED_ORIGINS, or the cookie is dropped. */
export const API_BASE_URL: string =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const CSRF_COOKIE = "csrftoken";
const CSRF_HEADER = "X-CSRFToken";
const SAFE_METHODS = new Set(["get", "head", "options", "trace"]);

export const axiosInstance = Axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: { Accept: "application/json" },
});

export function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${name}=`;
  for (const part of document.cookie.split("; ")) {
    if (part.startsWith(prefix)) return decodeURIComponent(part.slice(prefix.length));
  }
  return null;
}

/** Django only mints the CSRF cookie on a response that asked for it (`get_token`), so a cold
 *  visitor's first POST — register, or login — has nothing to echo back. This primes it.
 *
 *  `GET /api/v1/auth/me` is the endpoint, and it works because `MeView` now hands the cookie out
 *  from `dispatch` rather than from the body of `get()`: the view is `IsAuthenticated`, so an
 *  anonymous caller is refused inside DRF's `initial()` and the handler that used to call
 *  `get_token` never ran. Priming therefore returned `null` for exactly the visitor it existed to
 *  serve — the one who has never signed in — and every unsafe request from that browser repeated
 *  the failed prime, one wasted 403 apiece, until something else happened to mint a cookie. The
 *  403 body is still a 403; what matters is the `Set-Cookie` that now rides along with it.
 *
 *  Single-flight: a cold page paints several components at once, and without this each of their
 *  first writes would fire its own prime.
 */
let priming: Promise<string | null> | null = null;

export async function primeCsrfToken(): Promise<string | null> {
  const existing = readCookie(CSRF_COOKIE);
  if (existing) return existing;
  priming ??= (async () => {
    try {
      // `validateStatus` because the 403 is the expected answer for an anonymous visitor and is
      // not a failure of priming — the cookie is on that response.
      await axiosInstance.get("/api/v1/auth/me", { validateStatus: () => true });
      return readCookie(CSRF_COOKIE);
    } catch {
      return null; // offline backend: let the real request fail with its own error
    } finally {
      priming = null;
    }
  })();
  return priming;
}

axiosInstance.interceptors.request.use(async (config) => {
  const method = (config.method ?? "get").toLowerCase();
  if (SAFE_METHODS.has(method)) return config;
  const token = readCookie(CSRF_COOKIE) ?? (await primeCsrfToken());
  if (token) config.headers.set(CSRF_HEADER, token);
  return config;
});

/** The shape orval's axios client calls: it hands us a config and expects the response body. */
export const customInstance = <T>(
  config: AxiosRequestConfig,
  options?: AxiosRequestConfig,
): Promise<T> & { cancel: () => void } => {
  const controller = new AbortController();
  const promise = axiosInstance({
    ...config,
    ...options,
    signal: config.signal ?? controller.signal,
  }).then(({ data }) => data as T) as Promise<T> & { cancel: () => void };
  promise.cancel = () => controller.abort();
  return promise;
};

export default customInstance;

/** orval names these two on the generated hooks' error/body types. */
export type ErrorType<Error> = AxiosError<Error>;
export type BodyType<BodyData> = BodyData;

/** Every 4xx from this API is `{"detail": ...}` (spec §3). */
export function errorDetail(error: unknown, fallback = "Something went wrong."): string {
  const axiosError = error as AxiosError<{ detail?: unknown }> | undefined;
  const detail = axiosError?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && typeof detail[0] === "string") return detail[0];
  return fallback;
}
