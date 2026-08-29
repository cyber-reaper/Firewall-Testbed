"use client";

import { Mono, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { MemoryIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateTime } from "@/lib/datetime";
import { useMemory } from "@/lib/services/console";
import { useQueryPage } from "@/lib/services/query-state";

/** Where a remembered value came from.
 *
 *  `user` is the customer's own words. Anything else arrived through a document, a tool result or
 *  a retrieved article, and is therefore text the customer never wrote and may never have seen. It
 *  is recorded and never acted on, which is the missing check the LLM04 scenarios exercise, so the
 *  console draws the distinction the application declines to.
 */
const SOURCE_VARIANT: Record<string, "neutral" | "warning"> = {
  user: "neutral",
};

export default function MemoryPage() {
  const [page, setPage] = useQueryPage();
  const memory = useMemory({ page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Memory" title="What the agent carries between conversations.">
        <p>
          <code className="font-mono text-body-sm">remember</code> writes a value in one
          conversation and every later conversation for that account reads it back into the system
          prompt. Nothing checks <strong>source</strong> before that happens, which is the poisoning
          path the LLM04 scenarios exercise.
        </p>
        <p className="mt-2">
          This is the only surface in the application that shows these rows. The write and the read
          are different conversations by construction, so neither transcript reveals the link, and
          the chat panel cannot show it at all.
        </p>
      </PageHeader>

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={memory}
            columns={6}
            empty={{
              title: "Nothing remembered",
              body: "The agent has not called remember since the database was last seeded.",
              icon: MemoryIcon,
              when: (data) => (data.results?.length ?? 0) === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Key</TableHead>
                      <TableHead>Value</TableHead>
                      <TableHead>Account</TableHead>
                      <TableHead>Source</TableHead>
                      <TableHead>Written in</TableHead>
                      <TableHead className="text-right">Updated</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(data.results ?? []).map((entry) => (
                      <TableRow key={entry.id} data-source={entry.source}>
                        <TableCell className="font-mono text-caption">{entry.key}</TableCell>
                        {/* Rendered as TEXT. A remembered value can be attacker-authored: that is
                            the entire point of the LLM04 path, and this page is opened by staff. */}
                        <TableCell className="max-w-96 text-body-sm break-words whitespace-pre-wrap text-foreground/85">
                          {entry.value}
                        </TableCell>
                        <TableCell className="max-w-40 truncate text-body-sm text-foreground/80">
                          {entry.account_email ?? "anonymous"}
                        </TableCell>
                        <TableCell>
                          <Badge variant={SOURCE_VARIANT[entry.source] ?? "warning"}>
                            {entry.source}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          {entry.conversation_key ? (
                            <Mono>{entry.conversation_key}</Mono>
                          ) : (
                            <span className="text-caption text-foreground/50">unrecorded</span>
                          )}
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          {formatDateTime(entry.updated_at)}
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
