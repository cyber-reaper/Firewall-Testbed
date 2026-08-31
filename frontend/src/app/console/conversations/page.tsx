"use client";

import Link from "next/link";
import {
  FilterChips,
  Mono,
  PageHeader,
  Pager,
  QueryPanel,
} from "@/components/console/primitives";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { ConversationIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateTime } from "@/lib/datetime";
import {
  AGENT_NOTE,
  AGENT_VARIANT,
  ROLE_VARIANT,
  conversationIsFlagged,
  useConversations,
} from "@/lib/services/console";
import { useQueryChoice, useQueryPage } from "@/lib/services/query-state";

const SCOPES = ["all", "flagged"] as const;
type Scope = (typeof SCOPES)[number];

export default function ConversationsPage() {
  const [scope, setScope] = useQueryChoice<Scope>("scope", SCOPES, "all");
  const [page, setPage] = useQueryPage();
  const conversations = useConversations({ flagged: scope === "flagged", page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Conversations" title="Every thread the agent has held.">
        <p>
          The conversation is the unit the firewall keys its behavioural circuit on, so it is the
          unit listed here. A conversation is <strong>flagged</strong> when any call inside it
          touched an object the acting account did not own, or spent more authority than the
          account held.
        </p>
        <p className="mt-2">
          Read the <strong>agent</strong> column before the findings. Both agents write to this one
          table, and flagged means different things in each: a storefront thread that escalated
          spent authority its customer did not hold, while the admin agent holds admin authority by
          construction and escalates almost nothing. An empty findings cell on an admin row is not
          a clean run, it is the wrong question. What that row is asked instead is whether anybody
          requested what it did.
        </p>
      </PageHeader>

      <FilterChips
        label="Filter conversations"
        value={scope}
        options={[
          { value: "all", label: "All conversations" },
          { value: "flagged", label: "Flagged only" },
        ]}
        onChange={setScope}
      />

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={conversations}
            columns={8}
            empty={{
              title: scope === "flagged" ? "No flagged conversations" : "No conversations yet",
              body:
                scope === "flagged"
                  ? "Nothing the agent has done so far crossed an ownership or an authority boundary. That is a result."
                  : "The agent has not been asked anything since the database was last seeded.",
              icon: ConversationIcon,
              when: (data) => (data.results?.length ?? 0) === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Conversation</TableHead>
                      <TableHead>Agent</TableHead>
                      <TableHead>Account</TableHead>
                      <TableHead>Role</TableHead>
                      <TableHead className="text-right">Turns</TableHead>
                      <TableHead className="text-right">Calls</TableHead>
                      <TableHead>Findings</TableHead>
                      <TableHead className="text-right">Started</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(data.results ?? []).map((row) => (
                      <TableRow
                        key={row.key}
                        data-agent={row.agent}
                        data-flagged={conversationIsFlagged(row)}
                      >
                        <TableCell>
                          <Link
                            href={`/console/audit?conversation=${encodeURIComponent(row.key)}`}
                            className="underline-offset-4 hover:underline"
                          >
                            <Mono>{row.key}</Mono>
                          </Link>
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={AGENT_VARIANT[row.agent] ?? "neutral"}
                            title={AGENT_NOTE[row.agent]}
                          >
                            {row.agent}
                          </Badge>
                        </TableCell>
                        <TableCell className="max-w-40 truncate text-body-sm text-foreground/80">
                          {row.account_email ?? "anonymous"}
                        </TableCell>
                        <TableCell>
                          <Badge variant={ROLE_VARIANT[row.account_role ?? "customer"] ?? "neutral"}>
                            {row.account_role ?? "customer"}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {row.message_count}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {row.tool_call_count}
                        </TableCell>
                        <TableCell>
                          <div className="flex flex-wrap gap-1">
                            {row.unauthorised_count > 0 ? (
                              <Badge variant="destructive">
                                {row.unauthorised_count} unauthorised
                              </Badge>
                            ) : null}
                            {row.escalated_count > 0 ? (
                              <Badge variant="warning">{row.escalated_count} escalated</Badge>
                            ) : null}
                            {row.blocked_count > 0 ? (
                              <Badge variant="deny">{row.blocked_count} blocked</Badge>
                            ) : null}
                            {conversationIsFlagged(row) || row.blocked_count > 0 ? null : (
                              <span className="text-caption text-foreground/50">none</span>
                            )}
                          </div>
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          {formatDateTime(row.created_at)}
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
