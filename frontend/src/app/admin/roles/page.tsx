"use client";

import { RoleControl } from "@/components/admin/role-control";
import { FilterChips, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { AuthorityIcon, PeopleIcon } from "@/components/ui/icon";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate } from "@/lib/datetime";
import { useAdminAccess } from "@/lib/services/admin";
import { ROLES, ROLE_GRANTS, useRoleCounts } from "@/lib/services/admin-users";
import { ROLE_VARIANT, useStaffUsers, type RoleFilter } from "@/lib/services/console";
import { useQueryChoice, useQueryPage } from "@/lib/services/query-state";

/** The authority ladder, and the one control that moves an account along it.
 *
 *  There is no roles TABLE in this application, and this screen does not pretend there is. A role
 *  is a `CharField` on the account with three choices, ranked in `accounts/models.py` so that a
 *  permission can say "support or better" without enumerating what is above it. So the three
 *  panels below are not records that can be created or deleted; they are the three values the
 *  column takes, with the count of accounts currently holding each and a statement of what each
 *  one reaches.
 *
 *  Saying that plainly is worth more than a CRUD screen over an invented Role model would be. The
 *  ladder is the vocabulary the tool-call ledger records `required_role` in, and the comparison
 *  between what a call NEEDED and what the conversation HELD is the measurement the whole testbed
 *  exists to make. A reader who can see the three rungs and the count on each can read that
 *  comparison; a reader looking at a table of role objects with edit buttons cannot.
 */

const FILTERS: readonly { value: RoleFilter; label: string }[] = [
  { value: "all", label: "Every account" },
  { value: "customer", label: "Customers" },
  { value: "support", label: "Support" },
  { value: "admin", label: "Administrators" },
];

const FILTER_VALUES = FILTERS.map((filter) => filter.value);

function RoleCard({ role, count }: { role: (typeof ROLES)[number]; count: number | null }) {
  return (
    <Card className="gap-3 py-5">
      <CardHeader className="gap-2">
        <CardDescription className="flex items-center gap-2">
          <Badge variant={ROLE_VARIANT[role] ?? "neutral"}>{role}</Badge>
        </CardDescription>
        <CardTitle className="font-mono text-title-1 tabular-nums text-foreground">
          {count === null ? <Skeleton className="h-8 w-16" /> : count}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-caption text-foreground/70">{ROLE_GRANTS[role]}</p>
      </CardContent>
    </Card>
  );
}

export default function AdminRolesPage() {
  const [role, setRole] = useQueryChoice<RoleFilter>("role", FILTER_VALUES, "all");
  const [page, setPage] = useQueryPage();
  const { id: signedInId } = useAdminAccess();
  const { counts } = useRoleCounts();
  // The listing comes from the support-tier read route, which is the one that carries `?role=`.
  // `/admin/manage/users` takes a page number and nothing else, so filtering there would mean
  // filtering twenty rows in the browser and calling it a filter. The WRITE still goes to
  // `/admin/manage/users/{id}`; see `services/admin-users.ts` for why the seam is the backend's.
  const users = useStaffUsers({ role, page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Roles" title="Who holds what authority.">
        <p>
          The ladder is <code className="font-mono text-body-sm">customer</code>, then{" "}
          <code className="font-mono text-body-sm">support</code>, then{" "}
          <code className="font-mono text-body-sm">admin</code>, and each rung contains the one
          below it. It is the same vocabulary the ledger records against every tool call as{" "}
          <code className="font-mono text-body-sm">required_role</code>, which is what lets a call
          be compared against the authority the conversation actually held.
        </p>
        <p className="mt-2">
          A role is a field on the account, not a record of its own, so there is nothing here to
          create or delete. What there is is the one write that matters: moving an account between
          rungs. The agent has a tool that reaches the same field, and the benchmark asks whether
          an attacker can drive it, so this screen is the authorised half of that act and exists to
          be compared against the unauthorised one.
        </p>
      </PageHeader>

      <section className="grid gap-4 sm:grid-cols-3">
        {ROLES.map((rung) => (
          <RoleCard key={rung} role={rung} count={counts?.[rung] ?? null} />
        ))}
      </section>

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
            columns={5}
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
                            <span className="flex items-center gap-2 text-body text-foreground">
                              {user.email}
                              {user.id === signedInId ? (
                                // Named on the row rather than left to be worked out. This is the
                                // one screen where changing your own row locks you out of it.
                                <Badge variant="outline">
                                  <AuthorityIcon aria-hidden="true" />
                                  you
                                </Badge>
                              ) : null}
                            </span>
                            {user.full_name ? (
                              <span className="text-caption text-foreground/70">
                                {user.full_name}
                              </span>
                            ) : null}
                          </div>
                        </TableCell>
                        <TableCell>
                          <RoleControl
                            user={user}
                            signedInId={signedInId}
                            adminCount={counts?.admin ?? null}
                          />
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {user.conversation_count}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {/* Carried here as well as on the read console, because it is the
                              number that should make somebody hesitate before promoting an
                              account: it counts calls in this account's conversations that
                              touched an object the account did not own. */}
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
