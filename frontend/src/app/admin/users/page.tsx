"use client";

import { InactiveBadge, RoleBadge } from "@/components/admin/primitives";
import {
  CreateUserButton,
  DeactivateUserButton,
  EditUserButton,
  ReactivateUserButton,
} from "@/components/admin/user-form";
import { PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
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
import { formatDate, formatDateTime } from "@/lib/datetime";
import { useAdminUsers } from "@/lib/services/admin-users";
import { useQueryPage } from "@/lib/services/query-state";

/** The account record: create, correct, deactivate, restore.
 *
 *  Every column here is one the write surface can change or one the write surface caused, which
 *  is what separates this screen from `/console/accounts`. That one shows the same accounts
 *  annotated with what the AGENT did in their name (orders, conversations, unauthorised calls),
 *  because it is a reading surface and those counts are the finding. This one shows whether an
 *  account can sign in and when it last did, because those are the questions somebody
 *  administering it has.
 */
export default function AdminUsersPage() {
  const [page, setPage] = useQueryPage();
  const users = useAdminUsers({ page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Users" title="The accounts, and who can sign in." action={<CreateUserButton />}>
        <p>
          Ordered by email, twenty to a page, with no filter and no search: that is what{" "}
          <code className="font-mono text-body-sm">/admin/manage/users</code> offers, and a box
          that only searched the twenty rows already on screen would report an account missing
          because it sorted onto the next page.
        </p>
        <p className="mt-2">
          Deactivating an account does not delete it. Orders, reviews, conversations and every tool
          call recorded in its name all point at the row, and the tool-call ledger is the
          benchmark&rsquo;s evidence for what the agent did, so the backend clears{" "}
          <code className="font-mono text-body-sm">is_active</code> and keeps everything else. The
          row stays listed and the reverse is on it.
        </p>
      </PageHeader>

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={users}
            columns={6}
            empty={{
              title: "No accounts",
              body: "The database has no accounts at all. Run the seed command to create them.",
              icon: PeopleIcon,
              when: (data) => data.results.length === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Account</TableHead>
                      <TableHead>Role</TableHead>
                      <TableHead>Sign-in</TableHead>
                      <TableHead className="text-right">Created</TableHead>
                      <TableHead className="text-right">Last signed in</TableHead>
                      <TableHead className="text-right">Edit</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.results.map((user) => (
                      <TableRow key={user.id} data-role={user.role} data-active={user.is_active}>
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
                          <RoleBadge role={user.role} />
                        </TableCell>
                        <TableCell>
                          {user.is_active ? (
                            <span className="text-body-sm text-foreground/70">allowed</span>
                          ) : (
                            <InactiveBadge />
                          )}
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          {formatDate(user.date_joined)}
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          {/* Null means the account has never signed in, which for one created
                              here without a password is the permanent state rather than a gap in
                              the record. `formatDateTime` renders that as a dash. */}
                          {formatDateTime(user.last_login)}
                        </TableCell>
                        <TableCell>
                          <div className="flex justify-end gap-2">
                            <EditUserButton user={user} />
                            {user.is_active ? (
                              <DeactivateUserButton user={user} />
                            ) : (
                              <ReactivateUserButton user={user} />
                            )}
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <div className="px-6 pb-4">
                  <Pager count={data.count} page={page} onPage={setPage} />
                </div>
              </>
            )}
          </QueryPanel>
        </CardContent>
      </Card>
    </div>
  );
}
