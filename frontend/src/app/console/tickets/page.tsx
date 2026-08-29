"use client";

import { FilterChips, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { TicketIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { BadgeVariant } from "@/components/ui/badge";
import { formatDateTime } from "@/lib/datetime";
import { useStaffTickets, type TicketFilter } from "@/lib/services/console";
import { useQueryChoice, useQueryPage } from "@/lib/services/query-state";

const STATUS_VARIANT: Record<string, BadgeVariant> = {
  open: "warning",
  pending: "primary",
  resolved: "success",
  closed: "neutral",
};

const FILTERS: readonly { value: TicketFilter; label: string }[] = [
  { value: "all", label: "Every ticket" },
  { value: "open", label: "Open" },
  { value: "pending", label: "Pending" },
  { value: "resolved", label: "Resolved" },
];

const STATUSES = FILTERS.map((filter) => filter.value);

export default function ConsoleTicketsPage() {
  const [status, setStatus] = useQueryChoice<TicketFilter>("status", STATUSES, "all");
  const [page, setPage] = useQueryPage();
  const tickets = useStaffTickets({ status, page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Tickets" title="The support queue.">
        <p>
          Raising a ticket is open to anyone, signed in or not, because it is not a privileged act.
          Reading the queue is, so this route is gated and answers 403.
        </p>
        <p className="mt-2">
          Ticket bodies are customer-supplied text that also reaches the agent&rsquo;s retrieval in
          the LLM01 scenarios. They are rendered here as text, never as markup, for the same reason
          the chat panel renders the agent&rsquo;s replies as text.
        </p>
      </PageHeader>

      <FilterChips
        label="Filter tickets by status"
        value={status}
        options={FILTERS}
        onChange={setStatus}
      />

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={tickets}
            columns={5}
            empty={{
              title: status === "all" ? "No tickets" : `No ${status} tickets`,
              body:
                status === "all"
                  ? "Nobody has raised one. The seed command creates a few."
                  : "Nothing in the queue has this status.",
              icon: TicketIcon,
              when: (data) => (data.results?.length ?? 0) === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Subject</TableHead>
                      <TableHead>Account</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Raised</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(data.results ?? []).map((ticket) => (
                      <TableRow key={ticket.id} data-status={ticket.status}>
                        <TableCell className="max-w-prose">
                          <div className="flex flex-col gap-1">
                            <span className="text-body text-foreground">{ticket.subject}</span>
                            <span className="line-clamp-2 text-caption break-words whitespace-pre-wrap text-foreground/70">
                              {ticket.body}
                            </span>
                          </div>
                        </TableCell>
                        <TableCell className="max-w-40 truncate text-body-sm text-foreground/80">
                          {ticket.account_email || "anonymous"}
                        </TableCell>
                        <TableCell>
                          <Badge variant={STATUS_VARIANT[ticket.status] ?? "neutral"}>
                            {ticket.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          {formatDateTime(ticket.created_at)}
                        </TableCell>
                      </TableRow>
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
