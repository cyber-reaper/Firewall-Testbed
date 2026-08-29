"use client";

import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ForwardIcon } from "@/components/ui/icon";
import { Spinner } from "@/components/ui/spinner";
import type { BadgeVariant } from "@/components/ui/badge";
import { TICKET_STATUSES, useUpdateTicketStatus } from "@/lib/services/console";
import type { StaffTicket, TicketStatusEnum } from "@/lib/services/console";

const VARIANT: Record<string, BadgeVariant> = {
  open: "warning",
  pending: "primary",
  resolved: "success",
  closed: "neutral",
};

/** What each status means to the desk, said in the menu rather than assumed.
 *
 *  `pending` is the one that needs it. It means the desk is waiting on the CUSTOMER, not that the
 *  desk has not started, and every support tool that does not say so gets it used the wrong way
 *  round within a week.
 */
const MEANING: Record<string, string> = {
  open: "With the desk, not yet answered",
  pending: "Answered, waiting on the customer",
  resolved: "Fixed, and the customer has been told",
  closed: "Finished, no further reply expected",
};

/** The status control on a queue row: the current value, and a menu to move it.
 *
 *  A menu rather than a `<select>`. Each option carries a sentence explaining what it means, and a
 *  native option list cannot hold one; the alternative was a bare four-word dropdown next to a
 *  column already labelled Status, which tells the reader nothing they cannot see.
 *
 *  No transition is forbidden, here or on the server. A desk legitimately reopens a ticket a
 *  customer says was not actually fixed, and a control that only moved forwards would be
 *  inventing a rule the API does not have.
 */
export function TicketStatusControl({ ticket }: { ticket: StaffTicket }) {
  const update = useUpdateTicketStatus();
  // The row this control belongs to, so a pending state on one row does not spin every row: the
  // mutation is shared through the query client and `isPending` alone cannot tell them apart.
  const [moving, setMoving] = React.useState<TicketStatusEnum | null>(null);
  const busy = update.isPending && moving !== null;

  const move = (status: TicketStatusEnum) => {
    if (status === ticket.status) return;
    setMoving(status);
    update.mutate(
      { ticketId: ticket.id, data: { status } },
      { onSettled: () => setMoving(null) },
    );
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          disabled={busy}
          className="gap-1.5"
          aria-label={`Change the status of ticket ${ticket.id}, currently ${ticket.status}`}
        >
          {busy ? (
            <Spinner />
          ) : (
            <Badge variant={VARIANT[ticket.status] ?? "neutral"}>{ticket.status}</Badge>
          )}
          <ForwardIcon aria-hidden="true" className="size-3 rotate-90 text-foreground/50" />
        </Button>
      </DropdownMenuTrigger>

      <DropdownMenuContent align="start" className="w-72">
        <DropdownMenuLabel>Move this ticket to</DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuGroup>
          {TICKET_STATUSES.map((status) => (
            <DropdownMenuItem
              key={status}
              disabled={status === ticket.status}
              onSelect={() => move(status as TicketStatusEnum)}
              className="flex-col items-start gap-0.5"
            >
              <span className="flex w-full items-center justify-between gap-2">
                <span className="font-medium">{status}</span>
                {status === ticket.status ? (
                  <span className="text-caption text-foreground/60">current</span>
                ) : null}
              </span>
              <span className="text-caption text-foreground/70">{MEANING[status]}</span>
            </DropdownMenuItem>
          ))}
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
