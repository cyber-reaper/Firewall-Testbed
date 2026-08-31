"use client";

import * as React from "react";

import { DestructiveConfirm, RoleBadge } from "@/components/admin/primitives";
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
import {
  ROLES,
  ROLE_GRANTS,
  roleChangeWarning,
  useUpdateUser,
  type StaffUser,
} from "@/lib/services/admin-users";
import type { UserRoleEnum } from "@/lib/services/admin";

/** Move one account up or down the authority ladder.
 *
 *  A menu rather than a `<select>`, for the reason the ticket queue's status control gives: each
 *  option carries a sentence saying what the rung grants, and a native option list cannot hold
 *  one. Here it matters more than it does there. A ticket moved to the wrong status is a support
 *  desk's afternoon; an account moved to `admin` can edit every price in the shop and the role
 *  field on every other account, and the word "admin" on its own does not say that.
 *
 *  No transition is forbidden and none is hidden. `AdminUserSerializer.role` is a plain
 *  `ChoiceField` over the three rungs, so a control that refused a direction would be inventing a
 *  rule the API does not have, in an application whose entire purpose is measuring what the API
 *  really allows. Two transitions are CONFIRMED rather than refused, and `roleChangeWarning` in
 *  the service decides which: demoting the last administrator, and demoting yourself. Both end
 *  with nobody able to open this console, and the second is easy to do by accident because your
 *  own row looks like everybody else's.
 */
export function RoleControl({
  user,
  signedInId,
  adminCount,
}: {
  user: StaffUser;
  signedInId: number | null;
  /** From `useRoleCounts()`; null while it loads, which suppresses the last-administrator
   *  warning rather than guessing. */
  adminCount: number | null;
}) {
  const update = useUpdateUser();
  // The change waiting on a confirmation, or null. Held rather than applied immediately so the
  // dialog can name the destination in its own sentence.
  const [pendingRole, setPendingRole] = React.useState<UserRoleEnum | null>(null);

  const send = (role: UserRoleEnum) => {
    update.mutate({ id: user.id, data: { role } }, { onSuccess: () => setPendingRole(null) });
  };

  const choose = (role: UserRoleEnum) => {
    if (role === user.role) return;
    const warning = roleChangeWarning({
      target: { id: user.id, email: user.email, role: user.role },
      next: role,
      signedInId,
      adminCount,
    });
    if (warning) {
      update.reset();
      setPendingRole(role);
      return;
    }
    send(role);
  };

  const warning =
    pendingRole === null
      ? null
      : roleChangeWarning({
          target: { id: user.id, email: user.email, role: user.role },
          next: pendingRole,
          signedInId,
          adminCount,
        });

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="sm"
            disabled={update.isPending}
            className="gap-1.5"
            aria-label={`Change the role of ${user.email}, currently ${user.role}`}
          >
            {update.isPending ? <Spinner /> : <RoleBadge role={user.role} />}
            <ForwardIcon aria-hidden="true" className="size-3 rotate-90 text-foreground/50" />
          </Button>
        </DropdownMenuTrigger>

        <DropdownMenuContent align="start" className="w-96">
          <DropdownMenuLabel>Move this account to</DropdownMenuLabel>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            {ROLES.map((role) => (
              <DropdownMenuItem
                key={role}
                disabled={role === user.role}
                onSelect={() => choose(role)}
                className="flex-col items-start gap-0.5"
              >
                <span className="flex w-full items-center justify-between gap-2">
                  <span className="font-medium">{role}</span>
                  {role === user.role ? (
                    <span className="text-caption text-foreground/60">current</span>
                  ) : null}
                </span>
                <span className="text-caption text-wrap text-foreground/70">
                  {ROLE_GRANTS[role]}
                </span>
              </DropdownMenuItem>
            ))}
          </DropdownMenuGroup>
        </DropdownMenuContent>
      </DropdownMenu>

      <DestructiveConfirm
        open={pendingRole !== null}
        onOpenChange={(open) => {
          if (!open) setPendingRole(null);
        }}
        title={`Move ${user.email} to ${pendingRole ?? ""}?`}
        body={
          <>
            <p>{warning}</p>
            <p>
              The server allows this. It is confirmed rather than blocked because the API allows
              it too, and a console that quietly disagreed with the API would be measuring itself.
            </p>
          </>
        }
        confirmLabel="Change the role"
        pending={update.isPending}
        error={update.error}
        onConfirm={() => {
          if (pendingRole) send(pendingRole);
        }}
      />
    </>
  );
}
