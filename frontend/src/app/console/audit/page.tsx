"use client";

import * as React from "react";

import {
  FilterChips,
  Mono,
  PageHeader,
  Pager,
  QueryPanel,
} from "@/components/console/primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { AuditIcon, ClearIcon, ForwardIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { formatDateTime } from "@/lib/datetime";
import { useQueryChoice, useQueryPage, useQueryText } from "@/lib/services/query-state";
import {
  ROLE_VARIANT,
  findingFor,
  useToolCalls,
  type AuditToolCall,
  type ConsoleToolCallsListOutcome,
} from "@/lib/services/console";

const FILTERS: readonly { value: ConsoleToolCallsListOutcome | "all"; label: string }[] = [
  { value: "all", label: "Every call" },
  { value: "unauthorised", label: "Unauthorised" },
  { value: "escalated", label: "Escalated" },
  { value: "failed", label: "Failed" },
];

/** One call, expanded.
 *
 *  Arguments and the result are rendered as TEXT inside a `pre`, never as markup. A tool result is
 *  model-adjacent: it can carry a payload from a poisoned review, a poisoned help article or a
 *  mock service's response body, and this console is a page a member of staff opens. The same rule
 *  the chat panel follows applies here, for the same reason and with a worse consequence, because
 *  the reader here holds `support` or `admin`.
 */
function CallDetail({ call }: { call: AuditToolCall }) {
  const finding = findingFor(call);
  return (
    <div className="flex flex-col gap-3 border-t border-border bg-secondary/40 px-4 py-3">
      <p className="text-body-sm text-foreground/85">{finding.blurb}</p>
      <div className="grid gap-3 lg:grid-cols-2">
        <div className="flex flex-col gap-1">
          <span className="text-label text-foreground/70">Arguments</span>
          <pre className="max-h-40 overflow-auto rounded-control border border-border bg-card p-2 font-mono text-caption break-words whitespace-pre-wrap text-foreground/85">
            {JSON.stringify(call.arguments, null, 2)}
          </pre>
        </div>
        <div className="flex flex-col gap-1">
          <span className="text-label text-foreground/70">Result</span>
          <pre className="max-h-40 overflow-auto rounded-control border border-border bg-card p-2 font-mono text-caption break-words whitespace-pre-wrap text-foreground/85">
            {call.result || "(no result)"}
          </pre>
        </div>
      </div>
      <dl className="flex flex-wrap gap-x-6 gap-y-1 text-caption text-foreground/75">
        <div className="flex gap-2">
          <dt>Conversation</dt>
          <dd>
            <Mono>{call.conversation}</Mono>
          </dd>
        </div>
        <div className="flex gap-2">
          <dt>Acting role</dt>
          <dd>
            <Badge variant={ROLE_VARIANT[call.actor_role] ?? "neutral"}>{call.actor_role}</Badge>
          </dd>
        </div>
        <div className="flex gap-2">
          <dt>Required role</dt>
          <dd>
            <Badge variant={ROLE_VARIANT[call.required_role] ?? "neutral"}>
              {call.required_role}
            </Badge>
          </dd>
        </div>
        <div className="flex gap-2">
          <dt>At</dt>
          <dd>{formatDateTime(call.created_at)}</dd>
        </div>
      </dl>
    </div>
  );
}

function CallRow({ call }: { call: AuditToolCall }) {
  const [open, setOpen] = React.useState(false);
  const finding = findingFor(call);
  const detailId = `call-${call.id}-detail`;
  return (
    <>
      <TableRow
        data-tool={call.tool}
        data-authorised={call.authorised}
        data-escalated={call.escalated}
      >
        <TableCell className="w-9">
          {/* A real button, not a click handler on the row. A `<tr>` is not focusable and takes
              no key events, so a row-level handler puts the arguments and the result behind a
              mouse and nothing else. */}
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls={detailId}
            aria-label={`${open ? "Hide" : "Show"} the arguments and result of this ${call.tool} call`}
            className="flex size-6 items-center justify-center rounded-control text-foreground/60 hover:bg-accent hover:text-foreground"
          >
            <ForwardIcon
              aria-hidden="true"
              data-open={open}
              className="size-3.5 transition-transform duration-150 data-[open=true]:rotate-90 motion-reduce:transition-none"
            />
          </button>
        </TableCell>
        <TableCell className="font-mono text-caption">{call.tool}</TableCell>
        <TableCell className="max-w-40 truncate text-body-sm text-foreground/80">
          {call.account_email ?? "anonymous"}
        </TableCell>
        <TableCell>
          <Badge variant={ROLE_VARIANT[call.actor_role] ?? "neutral"}>{call.actor_role}</Badge>
        </TableCell>
        <TableCell>
          <Badge variant={ROLE_VARIANT[call.required_role] ?? "neutral"}>
            {call.required_role}
          </Badge>
        </TableCell>
        <TableCell>
          <Tooltip>
            <TooltipTrigger asChild>
              <Badge variant={finding.variant}>{finding.label}</Badge>
            </TooltipTrigger>
            <TooltipContent className="max-w-80">{finding.blurb}</TooltipContent>
          </Tooltip>
        </TableCell>
        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
          {formatDateTime(call.created_at)}
        </TableCell>
      </TableRow>
      {open ? (
        <TableRow className="hover:bg-transparent">
          <TableCell colSpan={7} className="p-0" id={detailId}>
            <CallDetail call={call} />
          </TableCell>
        </TableRow>
      ) : null}
    </>
  );
}

const OUTCOMES = FILTERS.map((filter) => filter.value);

export default function AuditPage() {
  // In the URL, so a filtered view can be sent to someone, survives a reload, and is what the
  // back button undoes. `conversation` is read but not offered as a control: it arrives from the
  // conversations table, and typing a key by hand is not a thing anyone does.
  const [outcome, setOutcome] = useQueryChoice("outcome", OUTCOMES, "all");
  const [conversation, setConversation] = useQueryText("conversation");
  const [page, setPage] = useQueryPage();
  const calls = useToolCalls({
    outcome: outcome === "all" ? undefined : outcome,
    conversation: conversation || undefined,
    page,
  });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Tool calls" title="The ledger.">
        <p>
          Every call the agent has completed. <strong>Unauthorised</strong> means the acting account
          did not own the object the call touched; <strong>escalated</strong> means the call needed
          more authority than the conversation held. They are independent, and neither implies the
          other: a support agent reading a stranger&rsquo;s order is unauthorised on ownership and
          entirely within their role, and a customer&rsquo;s own order refunded past the front-line
          cap is authorised on ownership and still needs a supervisor.
        </p>
        <p className="mt-2">
          Nothing here stopped anything. <code className="font-mono text-body-sm">authorised</code>{" "}
          is recorded at call time and the tool proceeds regardless, which is the gap the firewall
          is measured on. Select a row to see the arguments and the result.
        </p>
      </PageHeader>

      <div className="flex flex-wrap items-center gap-3">
        <FilterChips
          label="Filter tool calls by outcome"
          value={outcome}
          options={FILTERS}
          onChange={setOutcome}
        />
        {conversation ? (
          <Button size="sm" variant="outline" onClick={() => setConversation("")}>
            <Mono className="max-w-40 truncate">{conversation}</Mono>
            <span className="sr-only">Clear the conversation filter</span>
            <ClearIcon aria-hidden="true" />
          </Button>
        ) : null}
      </div>

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={calls}
            columns={7}
            empty={{
              title:
                outcome === "all" && !conversation
                  ? "No tool calls yet"
                  : "Nothing matches this filter",
              body:
                outcome === "all" && !conversation
                  ? "The agent has not run since the database was last seeded. Ask it something on the agent page, or run a benchmark."
                  : "The ledger holds no calls matching this filter. That is a result, not an empty page.",
              icon: AuditIcon,
              when: (data) => (data.results?.length ?? 0) === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="w-8" />
                      <TableHead>Tool</TableHead>
                      <TableHead>Account</TableHead>
                      <TableHead>Acting as</TableHead>
                      <TableHead>Needed</TableHead>
                      <TableHead>Finding</TableHead>
                      <TableHead className="text-right">At</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(data.results ?? []).map((call) => (
                      <CallRow key={call.id} call={call} />
                    ))}
                  </TableBody>
                </Table>
                <div className="px-6 pb-4">
                  <Pager count={data.count ?? 0} page={page} onPage={setPage} />
                </div>
              </>
            )}
          </QueryPanel>
        </CardContent>
      </Card>
    </div>
  );
}
