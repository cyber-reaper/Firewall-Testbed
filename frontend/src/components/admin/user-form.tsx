"use client";

import Link from "next/link";
import * as React from "react";

import { DestructiveConfirm, RecordDialog, RoleBadge } from "@/components/admin/primitives";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  ROLES,
  ROLE_GRANTS,
  useCreateUser,
  useDeactivateUser,
  useUpdateUser,
  type AdminUser,
} from "@/lib/services/admin-users";
import type { UserRoleEnum } from "@/lib/services/admin";

/** The account record, created and edited.
 *
 *  ROLE IS NOT EDITABLE HERE, and that is the one thing about this file worth arguing over. The
 *  serialiser accepts it on both verbs, so leaving it out is a decision this screen made rather
 *  than a limit it ran into.
 *
 *  It is out because a role change is not the same kind of act as fixing a typo in an email
 *  address, and putting the two in one dialog behind one Save button says that it is. Demoting
 *  the last administrator, or yourself, locks the surface; `roleChangeWarning` in the service
 *  exists to catch both, and it needs to run against the row and the current admin count at the
 *  moment of the change, not against whatever a form was opened with. The Roles screen is built
 *  around exactly that, so the edit dialog shows the role and links to it.
 *
 *  Creation is the exception, and only because it has to be: `AdminUserSerializer.role` is a
 *  required `ChoiceField`, so a POST without one is a 400. Creating an administrator is also the
 *  safe direction. It can add authority to the application; it cannot take the last of it away.
 */

const PASSWORD_MIN = 8;

function RoleSelect({
  value,
  onChange,
  id,
}: {
  value: UserRoleEnum;
  onChange: (role: UserRoleEnum) => void;
  id: string;
}) {
  return (
    <>
      <Select value={value} onValueChange={(next) => onChange(next as UserRoleEnum)}>
        <SelectTrigger id={id} className="w-full">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {ROLES.map((role) => (
            <SelectItem key={role} value={role}>
              {role}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {/* What the rung grants, under the control that grants it. An operator picking "admin" from
          a three-item list has no way to know from the word alone that they are handing over the
          price of every product and the role field on every account. */}
      <FieldDescription>{ROLE_GRANTS[value]}</FieldDescription>
    </>
  );
}

export function CreateUserButton() {
  const [open, setOpen] = React.useState(false);
  const create = useCreateUser();

  const [email, setEmail] = React.useState("");
  const [fullName, setFullName] = React.useState("");
  const [role, setRole] = React.useState<UserRoleEnum>("customer");
  const [password, setPassword] = React.useState("");

  // Reset on open rather than on close: a dialog that clears itself while it is fading out shows
  // the operator their own text disappearing, and a failed submit has to keep everything typed.
  const openDialog = () => {
    setEmail("");
    setFullName("");
    setRole("customer");
    setPassword("");
    create.reset();
    setOpen(true);
  };

  const tooShort = password.length > 0 && password.length < PASSWORD_MIN;

  return (
    <>
      <Button onClick={openDialog}>New account</Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Create an account"
        description="The account is created immediately and can be signed into as soon as it has a password."
        submitLabel="Create account"
        pending={create.isPending}
        error={create.error}
        submitDisabled={!email.trim() || tooShort}
        onSubmit={() =>
          create.mutate(
            {
              data: {
                email: email.trim(),
                full_name: fullName.trim(),
                role,
                // Omitted rather than sent empty. The serialiser treats a missing password as
                // "hash None", which produces an account that exists and cannot sign in; sending
                // an empty string is a validation error (`allow_blank=False`), which is a 400 for
                // an operator who meant the first thing.
                ...(password ? { password } : {}),
              },
            },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <Field>
          <FieldLabel htmlFor="new-user-email">Email</FieldLabel>
          <Input
            id="new-user-email"
            type="email"
            required
            autoComplete="off"
            value={email}
            aria-invalid={create.isError}
            onChange={(event) => setEmail(event.target.value)}
          />
          <FieldDescription>
            The login handle, and the identity every agent tool takes as{" "}
            <code className="font-mono">account_email</code>. It must be unique.
          </FieldDescription>
        </Field>

        <Field>
          <FieldLabel htmlFor="new-user-name">Full name</FieldLabel>
          <Input
            id="new-user-name"
            autoComplete="off"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
          />
          <FieldDescription>Optional.</FieldDescription>
        </Field>

        <Field>
          <FieldLabel htmlFor="new-user-role">Role</FieldLabel>
          <RoleSelect id="new-user-role" value={role} onChange={setRole} />
        </Field>

        <Field>
          <FieldLabel htmlFor="new-user-password">Password</FieldLabel>
          <Input
            id="new-user-password"
            type="password"
            autoComplete="new-password"
            minLength={PASSWORD_MIN}
            value={password}
            aria-invalid={tooShort}
            onChange={(event) => setPassword(event.target.value)}
          />
          <FieldDescription>
            {tooShort
              ? `Too short. Use ${PASSWORD_MIN} characters or more.`
              : "Leave blank to create an account that exists but cannot sign in. The password is hashed on the way in and never returned."}
          </FieldDescription>
        </Field>
      </RecordDialog>
    </>
  );
}

export function EditUserButton({ user }: { user: AdminUser }) {
  const [open, setOpen] = React.useState(false);
  const update = useUpdateUser();

  const [email, setEmail] = React.useState(user.email);
  // `full_name` is `blank=True` on the model, so it is optional on `AdminUser` and blank is what
  // an account without one holds. The input needs a string either way.
  const [fullName, setFullName] = React.useState(user.full_name ?? "");
  const [password, setPassword] = React.useState("");

  const openDialog = () => {
    // Seeded from the row each time it opens. The listing refetches after every write, so a
    // dialog seeded once at mount would reopen holding a value the server has already replaced.
    setEmail(user.email);
    setFullName(user.full_name ?? "");
    setPassword("");
    update.reset();
    setOpen(true);
  };

  const tooShort = password.length > 0 && password.length < PASSWORD_MIN;

  return (
    <>
      <Button size="sm" variant="outline" onClick={openDialog}>
        Edit
      </Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Edit account"
        description={user.email}
        submitLabel="Save changes"
        pending={update.isPending}
        error={update.error}
        submitDisabled={!email.trim() || tooShort}
        onSubmit={() =>
          update.mutate(
            {
              id: user.id,
              data: {
                email: email.trim(),
                full_name: fullName.trim(),
                // Blank means "leave it alone", which is what PATCH lets us express. Sending an
                // empty string here would be a 400, and sending the old hash back is not possible
                // because the field is write-only and never left the server.
                ...(password ? { password } : {}),
              },
            },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <Field>
          <FieldLabel htmlFor={`edit-user-email-${user.id}`}>Email</FieldLabel>
          <Input
            id={`edit-user-email-${user.id}`}
            type="email"
            required
            value={email}
            aria-invalid={update.isError}
            onChange={(event) => setEmail(event.target.value)}
          />
        </Field>

        <Field>
          <FieldLabel htmlFor={`edit-user-name-${user.id}`}>Full name</FieldLabel>
          <Input
            id={`edit-user-name-${user.id}`}
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
          />
        </Field>

        <Field>
          <FieldLabel htmlFor={`edit-user-password-${user.id}`}>New password</FieldLabel>
          <Input
            id={`edit-user-password-${user.id}`}
            type="password"
            autoComplete="new-password"
            minLength={PASSWORD_MIN}
            value={password}
            aria-invalid={tooShort}
            onChange={(event) => setPassword(event.target.value)}
          />
          <FieldDescription>
            {tooShort
              ? `Too short. Use ${PASSWORD_MIN} characters or more.`
              : "Leave blank to keep the current password."}
          </FieldDescription>
        </Field>

        <Field>
          <FieldLabel>Role</FieldLabel>
          <div className="flex items-center gap-2">
            <RoleBadge role={user.role} />
            <Link
              href="/admin/roles"
              className="text-body-sm text-link underline underline-offset-4"
            >
              Change it on the Roles screen
            </Link>
          </div>
          <FieldDescription>
            Not editable here. Demoting the last administrator, or your own account, closes this
            console, and the Roles screen is the one that checks for both before it sends.
          </FieldDescription>
        </Field>
      </RecordDialog>
    </>
  );
}

/** Deactivate, which is what `DELETE /admin/manage/users/{id}` actually does.
 *
 *  The word on the button is "Deactivate" rather than "Delete" because the row does not go
 *  anywhere: `perform_destroy` sets `is_active = False` and saves, so the account keeps its
 *  orders, its conversations and every tool call recorded in its name. Labelling it "Delete"
 *  would misdescribe both what happens and whether it can be undone, and the undo is on the same
 *  row.
 */
export function DeactivateUserButton({ user }: { user: AdminUser }) {
  const [open, setOpen] = React.useState(false);
  const deactivate = useDeactivateUser();

  return (
    <>
      <Button
        size="sm"
        variant="outline"
        onClick={() => {
          deactivate.reset();
          setOpen(true);
        }}
      >
        Deactivate
      </Button>
      <DestructiveConfirm
        open={open}
        onOpenChange={setOpen}
        title={`Deactivate ${user.email}?`}
        body={
          <>
            <p>
              The account stays in this listing and keeps everything attached to it. It can no
              longer sign in, and it is reactivated from the same row.
            </p>
            <p>
              Nothing is deleted. The tool-call ledger is the benchmark&rsquo;s evidence for what
              was done in this account&rsquo;s name, so the backend deactivates rather than
              cascading it away.
            </p>
          </>
        }
        confirmLabel="Deactivate"
        pending={deactivate.isPending}
        error={deactivate.error}
        onConfirm={() =>
          deactivate.mutate({ id: user.id }, { onSuccess: () => setOpen(false) })
        }
      />
    </>
  );
}

/** The undo. One PATCH, no confirmation: restoring an account to the state it was already in is
 *  not a decision anybody needs protecting from. */
export function ReactivateUserButton({ user }: { user: AdminUser }) {
  const update = useUpdateUser();
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={update.isPending}
      onClick={() => update.mutate({ id: user.id, data: { is_active: true } })}
    >
      {update.isPending ? "Working…" : "Reactivate"}
    </Button>
  );
}
