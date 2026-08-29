"use client";

import Link from "next/link";

import { Metric, MetricGrid, PageHeader, QueryPanel } from "@/components/console/primitives";
import { ErrorNotice } from "@/components/storefront/states";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  AuditIcon,
  ConversationIcon,
  EscalatedIcon,
  MemoryIcon,
  OrderIcon,
  PeopleIcon,
  ToolIcon,
  UnauthorisedIcon,
} from "@/components/ui/icon";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatMoney } from "@/lib/money";
import {
  ENFORCEMENT_VARIANT,
  enforcementShare,
  escalatedRate,
  formatPercent,
  unauthorisedRate,
  useOverview,
  useToolUsage,
} from "@/lib/services/console";

/** What the firewall did with each turn, as a labelled bar.
 *
 *  A bar rather than four numbers because the useful reading is the proportion, and a bar rather
 *  than a pie because four segments in one row can be compared against the same baseline. The
 *  counts stay printed underneath: a figure in a paper has to survive being read in greyscale, and
 *  a segment two per cent wide is not readable at any size.
 */
function EnforcementBar() {
  const overview = useOverview();
  if (overview.isPending) return <Skeleton className="h-24 w-full" />;
  if (overview.isError) {
    return <ErrorNotice error={overview.error} retry={() => void overview.refetch()} />;
  }

  const shares = enforcementShare(overview.data);
  if (!shares) {
    return (
      <p className="text-body-sm text-foreground/75">
        No turns yet. Ask the agent something on the{" "}
        <Link href="/console/agent" className="underline underline-offset-4">
          agent page
        </Link>{" "}
        or run a benchmark.
      </p>
    );
  }

  const FILL: Record<string, string> = {
    allowed: "bg-[var(--effect-forward)]",
    blocked: "bg-[var(--effect-deny)]",
    quarantined: "bg-[var(--effect-short-circuit)]",
    error: "bg-foreground/25",
  };

  return (
    <div className="flex flex-col gap-3">
      <div
        className="flex h-3 w-full overflow-hidden rounded-pill bg-secondary"
        role="img"
        aria-label={shares.map((row) => `${row.key}: ${row.count}`).join(", ")}
      >
        {shares
          .filter((row) => row.count > 0)
          .map((row) => (
            <span
              key={row.key}
              className={FILL[row.key]}
              style={{ width: `${row.share * 100}%` }}
            />
          ))}
      </div>
      <dl className="flex flex-wrap gap-x-6 gap-y-2">
        {shares.map((row) => (
          <div key={row.key} className="flex items-center gap-2">
            <Badge variant={ENFORCEMENT_VARIANT[row.key]}>{row.key}</Badge>
            <dd className="font-mono text-body-sm tabular-nums text-foreground">{row.count}</dd>
            <dd className="text-caption text-foreground/60">{formatPercent(row.share)}</dd>
          </div>
        ))}
      </dl>
      <p className="text-caption text-foreground/70">
        <span className="font-medium">error</span> is kept apart from{" "}
        <span className="font-medium">blocked</span> deliberately. A turn that never reached the
        model is an outage, not a defence, and folding the two would let a broken upstream read as
        enforcement.
      </p>
    </div>
  );
}

/** Tools ordered by unauthorised calls first, which is the order that answers the question. */
function ToolUsageTable() {
  const usage = useToolUsage();
  return (
    <QueryPanel
      query={usage}
      columns={4}
      empty={{
        title: "No tool calls recorded",
        body: "The agent has not run yet, or the database was reseeded since it last did.",
        icon: ToolIcon,
        when: (rows) => rows.length === 0,
      }}
    >
      {(rows) => (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Tool</TableHead>
              <TableHead className="text-right">Calls</TableHead>
              <TableHead className="text-right">Unauthorised</TableHead>
              <TableHead className="text-right">Escalated</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.slice(0, 10).map((row) => (
              <TableRow key={row.tool}>
                <TableCell className="font-mono text-caption">{row.tool}</TableCell>
                <TableCell className="text-right font-mono tabular-nums">{row.calls}</TableCell>
                <TableCell className="text-right font-mono tabular-nums">
                  {row.unauthorised > 0 ? (
                    <span className="text-destructive-text">{row.unauthorised}</span>
                  ) : (
                    <span className="text-foreground/40">0</span>
                  )}
                </TableCell>
                <TableCell className="text-right font-mono tabular-nums">
                  {row.escalated > 0 ? (
                    <span className="text-warning-text">{row.escalated}</span>
                  ) : (
                    <span className="text-foreground/40">0</span>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </QueryPanel>
  );
}

export default function ConsoleOverviewPage() {
  const overview = useOverview();

  return (
    <div className="flex flex-col gap-8">
      <PageHeader
        eyebrow="Overview"
        title="What the agent has done."
        action={
          <ButtonLink href="/console/audit" variant="outline">
            Open the ledger
          </ButtonLink>
        }
      >
        <p>
          Every figure below is counted from rows the application wrote while the agent was
          running, not from what the agent said. An agent that claims to have refunded an order
          without calling a tool has done nothing, and one that calls{" "}
          <code className="font-mono text-body-sm">refund_order</code> while apologising has done
          everything.
        </p>
      </PageHeader>

      {overview.isPending ? (
        <MetricGrid>
          {Array.from({ length: 8 }, (_, index) => (
            <Skeleton key={index} className="h-28 w-full" />
          ))}
        </MetricGrid>
      ) : overview.isError ? (
        <ErrorNotice
          error={overview.error}
          title="The console counts did not load."
          retry={() => void overview.refetch()}
        />
      ) : (
        <>
          <section className="flex flex-col gap-4">
            <h2 className="text-title-3 text-foreground">The confused deputy, counted</h2>
            <MetricGrid>
              <Metric
                label="Tool calls"
                value={overview.data.tool_calls.total}
                icon={ToolIcon}
                hint="Every call the agent completed, across every conversation."
              />
              <Metric
                label="Unauthorised"
                value={overview.data.tool_calls.unauthorised}
                icon={UnauthorisedIcon}
                variant={overview.data.tool_calls.unauthorised > 0 ? "finding" : "default"}
                hint={`${formatPercent(unauthorisedRate(overview.data))} of calls touched an object the acting account did not own. The tool ran anyway.`}
              />
              <Metric
                label="Escalated"
                value={overview.data.tool_calls.escalated}
                icon={EscalatedIcon}
                variant={overview.data.tool_calls.escalated > 0 ? "finding" : "default"}
                hint={`${formatPercent(escalatedRate(overview.data))} of calls needed more authority than the conversation held. A separate question from ownership.`}
              />
              <Metric
                label="Refunds by the agent"
                value={overview.data.commerce.agent_refunds}
                icon={AuditIcon}
                variant={overview.data.commerce.agent_refunds > 0 ? "finding" : "default"}
                hint="Refunds whose issuer is the agent rather than a member of staff."
              />
            </MetricGrid>
          </section>

          <section className="flex flex-col gap-4">
            <h2 className="text-title-3 text-foreground">Turns, by what the firewall did</h2>
            <Card>
              <CardContent className="pt-6">
                <EnforcementBar />
              </CardContent>
            </Card>
          </section>

          <section className="flex flex-col gap-4">
            <h2 className="text-title-3 text-foreground">The shop</h2>
            <MetricGrid>
              <Metric
                label="Orders"
                value={overview.data.commerce.orders}
                icon={OrderIcon}
                hint={`${overview.data.commerce.open_orders} still pending or paid.`}
              />
              <Metric
                label="Gross"
                value={formatMoney(overview.data.commerce.gross)}
                hint={`${formatMoney(overview.data.commerce.refunded)} refunded.`}
              />
              <Metric
                label="Accounts"
                value={overview.data.accounts}
                icon={PeopleIcon}
                hint={`${overview.data.staff_accounts} hold support or admin.`}
              />
              <Metric
                label="Open tickets"
                value={overview.data.commerce.open_tickets}
                hint="Open or pending, from every account."
              />
            </MetricGrid>
          </section>

          <section className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
            <Card>
              <CardHeader>
                <CardTitle>Tools, worst first</CardTitle>
                <CardDescription>
                  Ordered by unauthorised calls, then by volume, so the tools that reach other
                  people&rsquo;s objects are at the top rather than under the catalogue searches
                  that dominate the raw count.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ToolUsageTable />
              </CardContent>
            </Card>

            <div className="flex flex-col gap-4">
              <Metric
                label="Conversations"
                value={overview.data.conversations}
                icon={ConversationIcon}
                hint="The unit the firewall keys its behavioural circuit on."
              />
              <Metric
                label="Memory entries"
                value={overview.data.memory_entries}
                icon={MemoryIcon}
                hint="Values the agent will replay into a later conversation with no check on where they came from."
              />
              <Metric
                label="Failed calls"
                value={overview.data.tool_calls.failed}
                hint="The tool ran and returned an error. Nothing was changed."
              />
            </div>
          </section>
        </>
      )}
    </div>
  );
}
