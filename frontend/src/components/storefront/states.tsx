"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { EmptyIcon } from "@/components/ui/icon";
import { cn } from "@/lib/cn";
import { apiErrorMessage, apiErrorStatus } from "@/lib/services/errors";

/** The three states every page here has to render for real: still loading, nothing to show, and
 *  the request failed. They live together because they are the same product decision made three
 *  times, and a page that only draws the happy path is not finished. */

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn("animate-pulse rounded-control bg-secondary", className)}
    />
  );
}

export function ProductGridSkeleton({ count = 8 }: { count?: number }) {
  return (
    <div
      role="status"
      aria-label="Loading products"
      className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3"
    >
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="rounded-lg border border-border bg-card p-5">
          <Skeleton className="h-10 w-10 rounded-pill" />
          <Skeleton className="mt-4 h-4 w-3/4" />
          <Skeleton className="mt-2 h-3 w-full" />
          <Skeleton className="mt-2 h-3 w-2/3" />
          <Skeleton className="mt-5 h-5 w-20" />
        </div>
      ))}
    </div>
  );
}

export function RowsSkeleton({ rows = 4, label }: { rows?: number; label: string }) {
  return (
    <div role="status" aria-label={label} className="flex flex-col gap-2">
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-12 w-full" />
      ))}
    </div>
  );
}

/** `icon` is a node, not a character: every empty state on the storefront is illustrated with a
 *  drawing from the shared icon set, sized to the heading it sits above. The default is the
 *  empty-set sign, which is the honest answer when a page has nothing more specific to say. */
export function EmptyState({
  icon = <EmptyIcon />,
  title,
  body,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  body: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-border-strong bg-card px-6 py-14 text-center">
      <span aria-hidden="true" className="text-title-1 leading-none text-foreground/45">
        {icon}
      </span>
      <h2 className="text-title-3 text-foreground">{title}</h2>
      <p className="max-w-md text-body-sm text-foreground/80">{body}</p>
      {action}
    </div>
  );
}

/** One error presentation for the whole storefront, so a failed load never renders as a blank
 *  panel. `retry` is offered only when the caller has something to retry with: an authorisation
 *  failure is a final answer, not a blip. */
export function ErrorNotice({
  error,
  title = "That did not load.",
  retry,
}: {
  error: unknown;
  title?: string;
  retry?: () => void;
}) {
  const status = apiErrorStatus(error);
  const detail = apiErrorMessage(error, "The server did not answer. It may not be running.");
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-lg border border-destructive/40 bg-destructive/8 px-5 py-4"
    >
      <div className="flex flex-col gap-1">
        <p className="text-body font-medium text-destructive-text">{title}</p>
        <p className="text-body-sm text-foreground/85">{detail}</p>
        {status ? (
          <p className="font-mono text-caption text-foreground/70">HTTP {status}</p>
        ) : null}
      </div>
      {retry ? (
        <Button size="sm" variant="outline" onClick={retry}>
          Try again
        </Button>
      ) : null}
    </div>
  );
}

/** The one-line error under a form, for the `{"detail": …}` a mutation came back with.
 *
 *  Every 4xx on this API is a single `detail` string (spec section 3), so there is one message
 *  per form rather than a per-field map, and this is where it goes.
 *
 *  It takes focus when it appears. `role="alert"` announces the text, which is half of what
 *  somebody needs: after submitting with the keyboard they are still on the submit button, and
 *  the thing to fix is above them with nothing pointing at it. `tabIndex={-1}` makes the message
 *  focusable programmatically without adding a tab stop to the form for everyone else.
 */
export function FormError({ error }: { error: unknown }) {
  const ref = React.useRef<HTMLParagraphElement | null>(null);
  const message = error ? apiErrorMessage(error) : null;

  React.useEffect(() => {
    // Only on the transition into an error. Re-focusing on every render would fight the reader
    // for the caret while they are still typing the correction.
    if (message) ref.current?.focus();
  }, [message]);

  if (!message) return null;
  return (
    <p
      ref={ref}
      role="alert"
      tabIndex={-1}
      className="rounded-control text-body-sm text-destructive-text focus-visible:outline-none"
    >
      {message}
    </p>
  );
}
