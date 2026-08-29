"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import * as React from "react";

/** State that lives in the URL rather than in a component.
 *
 *  Every filter and page number in the console goes through this, and the reason is not tidiness.
 *  These screens exist to be cited: someone reads a finding, opens the ledger, filters to the
 *  unauthorised calls on page two, and then has to be able to send that view to a supervisor or
 *  paste it into a paper. `useState` cannot be sent to anyone. It also loses the view on reload,
 *  breaks the back button (the browser goes to the previous PAGE rather than the previous
 *  filter), and makes a screenshot unreproducible.
 *
 *  `replace` rather than `push`, and `scroll: false`: clicking through four filter chips should
 *  leave one entry in the history, not four, and should not jump the reader back to the top of a
 *  table they were reading. The back button then leaves the console, which is what a reader
 *  expects from it after they have finished filtering.
 *
 *  A parameter equal to its default is REMOVED rather than written. Otherwise the first click on
 *  a page produces `?outcome=all&page=1`, which is a URL that says nothing, and two URLs that
 *  render the same view.
 */
function useSetParams(): (updates: Record<string, string | number | null>) => void {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  return React.useCallback(
    (updates) => {
      const next = new URLSearchParams(searchParams.toString());
      for (const [key, value] of Object.entries(updates)) {
        if (value === null || value === "") next.delete(key);
        else next.set(key, String(value));
      }
      const query = next.toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router, searchParams],
  );
}

/** One string parameter from a closed set, with a default that is never written to the URL. */
export function useQueryChoice<T extends string>(
  key: string,
  allowed: readonly T[],
  fallback: T,
): [T, (value: T) => void] {
  const searchParams = useSearchParams();
  const setParams = useSetParams();
  const raw = searchParams.get(key);
  // An unrecognised value in a hand-edited URL falls back rather than being passed to the API,
  // which would answer 400 and render an error panel for what is really a typo.
  const value = allowed.includes(raw as T) ? (raw as T) : fallback;

  const set = React.useCallback(
    (next: T) => {
      // Changing a filter always returns to the first page. Page 3 of "every call" is very
      // unlikely to be page 3 of "unauthorised", and staying there shows an empty table that
      // reads as a filter matching nothing.
      setParams({ [key]: next === fallback ? null : next, page: null });
    },
    [fallback, key, setParams],
  );

  return [value, set];
}

/** A free-text parameter, for an account email or a conversation key arrived at from a link. */
export function useQueryText(key: string): [string, (value: string) => void] {
  const searchParams = useSearchParams();
  const setParams = useSetParams();
  const value = searchParams.get(key) ?? "";
  const set = React.useCallback(
    (next: string) => setParams({ [key]: next.trim() || null, page: null }),
    [key, setParams],
  );
  return [value, set];
}

/** The page number. One-based, and page 1 is never written. */
export function useQueryPage(): [number, (page: number) => void] {
  const searchParams = useSearchParams();
  const setParams = useSetParams();
  const parsed = Number.parseInt(searchParams.get("page") ?? "1", 10);
  const page = Number.isFinite(parsed) && parsed > 0 ? parsed : 1;
  const set = React.useCallback(
    (next: number) => setParams({ page: next <= 1 ? null : next }),
    [setParams],
  );
  return [page, set];
}
