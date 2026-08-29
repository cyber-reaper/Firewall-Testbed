"use client";

import * as React from "react";

import { ErrorNotice } from "@/components/storefront/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { EmptyIcon, type IconComponent } from "@/components/ui/icon";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/cn";

/** The pieces every console page is built from.
 *
 *  They exist because nine pages showing tables of the same four states (loading, empty, failed,
 *  rows) is nine chances for those states to be drawn differently, and because a console whose
 *  tables disagree about what "no rows" looks like is a console a reader stops trusting before
 *  they get to the numbers.
 */

export function PageHeader({
  eyebrow,
  title,
  children,
  action,
}: {
  eyebrow: string;
  title: string;
  children?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div className="flex max-w-3xl flex-col gap-2">
        <span className="eyebrow text-primary-text">{eyebrow}</span>
        <h1 className="text-page-title text-foreground">{title}</h1>
        {children ? <div className="text-body text-foreground/85">{children}</div> : null}
      </div>
      {action}
    </div>
  );
}

/** One headline number.
 *
 *  `hint` is not decoration. Every figure on the overview is a measurement with a definition, and
 *  a dashboard that shows "12" without saying twelve of what invites the reader to guess. The
 *  guess is usually the wrong one of unauthorised and escalated.
 */
export function Metric({
  label,
  value,
  hint,
  icon: Icon,
  variant,
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon?: IconComponent;
  variant?: "default" | "finding";
}) {
  return (
    <Card
      className={cn(
        "gap-3 py-5",
        // A finding is a number that should not be zero-by-accident. It carries the destructive
        // edge only when it is non-zero, so a clean run does not render a wall of red.
        variant === "finding" && "border-destructive/40",
      )}
    >
      <CardHeader className="gap-1">
        <CardDescription className="flex items-center gap-2 text-label text-foreground/70">
          {Icon ? <Icon className="size-4" aria-hidden="true" /> : null}
          {label}
        </CardDescription>
        <CardTitle className="font-mono text-title-1 tabular-nums text-foreground">
          {value}
        </CardTitle>
      </CardHeader>
      {hint ? (
        <CardContent>
          <p className="text-caption text-foreground/70">{hint}</p>
        </CardContent>
      ) : null}
    </Card>
  );
}

export function MetricGrid({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{children}</div>
  );
}

export function TableSkeleton({ rows = 6, columns = 5 }: { rows?: number; columns?: number }) {
  return (
    <Table>
      <TableBody>
        {Array.from({ length: rows }, (_, row) => (
          <TableRow key={row}>
            {Array.from({ length: columns }, (_, column) => (
              <TableCell key={column}>
                <Skeleton className="h-4 w-full" />
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export function NoRows({
  title,
  body,
  icon: Icon = EmptyIcon,
}: {
  title: string;
  body: string;
  icon?: IconComponent;
}) {
  return (
    <Empty className="border border-dashed border-border-strong">
      <EmptyHeader>
        <EmptyMedia variant="icon">
          <Icon />
        </EmptyMedia>
        <EmptyTitle>{title}</EmptyTitle>
        <EmptyDescription>{body}</EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}

/** Loading, failed, empty, or rows. One decision, made once.
 *
 *  Written as a function taking a render callback rather than as a component wrapping children,
 *  because `data` has to be narrowed to the loaded type before the rows are built and a component
 *  boundary would lose that narrowing.
 */
export function QueryPanel<T>({
  query,
  empty,
  columns = 5,
  children,
}: {
  query: { isPending: boolean; isError: boolean; error: unknown; data?: T; refetch: () => unknown };
  empty: { title: string; body: string; icon?: IconComponent; when: (data: T) => boolean };
  columns?: number;
  children: (data: T) => React.ReactNode;
}) {
  if (query.isPending) return <TableSkeleton columns={columns} />;
  if (query.isError) {
    return (
      <ErrorNotice
        error={query.error}
        title="That did not load."
        retry={() => void query.refetch()}
      />
    );
  }
  const data = query.data as T;
  if (empty.when(data)) {
    return <NoRows title={empty.title} body={empty.body} icon={empty.icon} />;
  }
  return <>{children(data)}</>;
}

/** Page N of M, for the DRF page-number paginator.
 *
 *  Page size is fixed at twenty by `REST_FRAMEWORK["PAGE_SIZE"]` and the response carries only
 *  `count`, `next` and `previous`, so the total is derived rather than sent. It is derived here
 *  once instead of in each of the six tables that paginate.
 */
export function Pager({
  count,
  page,
  onPage,
  pageSize = 20,
}: {
  count: number;
  page: number;
  onPage: (page: number) => void;
  pageSize?: number;
}) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  return (
    <div className="flex items-center justify-between gap-4 border-t border-border pt-4">
      <p className="text-caption text-foreground/70">
        Page {page} of {pages} <span className="text-foreground/50">({count} rows)</span>
      </p>
      <div className="flex gap-2">
        <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          Previous
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={page >= pages}
          onClick={() => onPage(page + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}

/** A closed set of filter chips.
 *
 *  A ToggleGroup would be the shadcn answer for two to seven options, and these are all in range,
 *  but every one of these filters also has to survive being read off a screenshot in a paper: a
 *  pressed toggle and an unpressed one differ by a background tint, and a badge that says
 *  "unauthorised" next to three that do not is legible in greyscale. `aria-pressed` carries the
 *  state properly for anyone not reading the tint.
 */
export function FilterChips<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: readonly { value: T; label: string; count?: number }[];
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label={label}>
      {options.map((option) => (
        <Button
          key={option.value}
          size="sm"
          variant={option.value === value ? "secondary" : "ghost"}
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
          className="rounded-pill"
        >
          {option.label}
          {option.count === undefined ? null : (
            <Badge variant="neutral" className="ml-1">
              {option.count}
            </Badge>
          )}
        </Button>
      ))}
    </div>
  );
}

/** A value that is a machine identifier, not prose: an order number, a conversation key, a tool
 *  name, a JSON argument. Monospaced and tabular so a column of them lines up. */
export function Mono({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <span className={cn("font-mono text-caption tabular-nums", className)}>{children}</span>
  );
}
