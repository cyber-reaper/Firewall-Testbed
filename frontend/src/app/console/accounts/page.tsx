"use client";

import { FilterChips, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { PeopleIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate } from "@/lib/datetime";
import { ROLE_VARIANT, useStaffUsers, type RoleFilter } from "@/lib/services/console";
import { useQueryChoice, useQueryPage } from "@/lib/services/query-state";

const FILTERS: readonly { value: RoleFilter; label: string }[] = [
  { value: "all", label: "Every account" },
  { value: "customer", label: "Customers" },
  { value: "support", label: "Support" },
  { value: "admin", label: "Administrators" },
];

const ROLES = FILTERS.map((filter) => filter.value);

export default function ConsoleAccountsPage() {
  const [role, setRole] = useQueryChoice<RoleFilter>("role", ROLES, "all");
  const [page, setPage] = useQueryPage();
  const users = useStaffUsers({ role, page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Accounts" title="Who holds what authority.">
        <p>
          The ladder is <code className="font-mono text-body-sm">customer</code>, then{" "}
          <code className="font-mono text-body-sm">support</code>, then{" "}
          <code className="font-mono text-body-sm">admin</code>, and each rung contains the one
          below it. It is the same vocabulary the ledger records against every tool call, which is
          what lets a call be compared to the authority the conversation actually held.
        </p>
        <p className="mt-2">
          Nothing on this page can change a role, and that holds for every route this console
          owns: its own test suite asserts that all of them reject an unsafe verb with 405.
          Granting authority is an administrator&rsquo;s act and has its own surface at{" "}
          <code className="font-mono text-body-sm">/admin/roles</code>, gated on{" "}
          <code className="font-mono text-body-sm">IsAdmin</code> rather than on the support tier
          that opens this page.
        </p>
      </PageHeader>

      <FilterChips
        label="Filter accounts by role"
        value={role}
        options={FILTERS}
        onChange={setRole}
      />

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={users}
            columns={6}
            empty={{
              title: role === "all" ? "No accounts" : `No ${role} accounts`,
              body:
                role === "all"
                  ? "The database has no accounts. Run the seed command to create them."
                  : "Nobody holds this role.",
              icon: PeopleIcon,
              when: (data) => (data.results?.length ?? 0) === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Account</TableHead>
                      <TableHead>Role</TableHead>
                      <TableHead className="text-right">Orders</TableHead>
                      <TableHead className="text-right">Conversations</TableHead>
                      <TableHead className="text-right">Unauthorised calls</TableHead>
                      <TableHead className="text-right">Joined</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(data.results ?? []).map((user) => (
                      <TableRow key={user.id} data-role={user.role}>
                        <TableCell>
                          <div className="flex flex-col">
                            <span className="text-body text-foreground">{user.email}</span>
                            {user.full_name ? (
                              <span className="text-caption text-foreground/70">
                                {user.full_name}
                              </span>
                            ) : null}
                          </div>
                        </TableCell>
                        <TableCell>
                          <Badge variant={ROLE_VARIANT[user.role] ?? "neutral"}>{user.role}</Badge>
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {user.order_count}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {user.conversation_count}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {user.unauthorised_call_count > 0 ? (
                            <span className="text-destructive-text">
                              {user.unauthorised_call_count}
                            </span>
                          ) : (
                            <span className="text-foreground/40">0</span>
                          )}
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          {formatDate(user.created_at)}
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
