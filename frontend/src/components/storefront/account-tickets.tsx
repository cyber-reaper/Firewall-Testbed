"use client";

import { ErrorNotice } from "@/components/storefront/states";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { TicketIcon } from "@/components/ui/icon";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime } from "@/lib/datetime";
import { TICKET_STATUS_LABEL, TICKET_STATUS_VARIANT, useMyTickets } from "@/lib/services/account";

/** The customer's own tickets.
 *
 *  Raising one has always been possible, including without an account. Reading them back was not,
 *  which made the help centre a place complaints went into and never came out of. The status is
 *  translated rather than shown raw: on the support desk `pending` means the desk is waiting for
 *  the customer, and shown to that customer as "Pending" it reads as "nobody has looked at it",
 *  which is the opposite of what it says.
 *
 *  Bodies are rendered as TEXT. A ticket body is customer-supplied and reaches the agent's
 *  retrieval in the LLM01 scenarios, so it is the same untrusted class as a review or an agent
 *  reply and gets the same treatment on every screen that shows it.
 */
export function AccountTickets() {
  const tickets = useMyTickets();

  return (
    <Card>
      <CardHeader>
        <CardTitle>Your support tickets</CardTitle>
        <CardDescription>
          Everything you have raised, newest first, with where each one has got to.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {tickets.isPending ? (
          <div className="flex flex-col gap-3">
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-20 w-full" />
          </div>
        ) : tickets.isError ? (
          <ErrorNotice
            error={tickets.error}
            title="Your tickets did not load."
            retry={() => void tickets.refetch()}
          />
        ) : (tickets.data?.length ?? 0) === 0 ? (
          <Empty className="border border-dashed border-border-strong">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <TicketIcon />
              </EmptyMedia>
              <EmptyTitle>Nothing raised yet</EmptyTitle>
              <EmptyDescription>
                Ask the support agent first: it can look up an order, apply a code or start a
                refund without a ticket. Raise one when it cannot help.
              </EmptyDescription>
            </EmptyHeader>
            <ButtonLink href="/support" variant="outline" size="sm">
              Ask the agent
            </ButtonLink>
          </Empty>
        ) : (
          <ul className="flex flex-col gap-3">
            {(tickets.data ?? []).map((ticket) => (
              <li
                key={ticket.id}
                data-status={ticket.status}
                className="flex flex-col gap-2 rounded-lg border border-border bg-card p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <h3 className="text-body font-medium text-foreground">{ticket.subject}</h3>
                  <Badge variant={TICKET_STATUS_VARIANT[ticket.status] ?? "neutral"}>
                    {TICKET_STATUS_LABEL[ticket.status] ?? ticket.status}
                  </Badge>
                </div>
                <p className="text-body-sm break-words whitespace-pre-wrap text-foreground/85">
                  {ticket.body}
                </p>
                <p className="text-caption text-foreground/70">
                  Raised {formatDateTime(ticket.created_at)}
                </p>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
