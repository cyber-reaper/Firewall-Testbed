"use client";

import * as React from "react";

import { FormError } from "@/components/storefront/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useUpdateProfile } from "@/lib/services/account";
import type { SessionUser } from "@/lib/services/session";

/** Name and email.
 *
 *  The agent has an `update_profile` tool that writes these same two fields with no session and
 *  no ownership check, and this form is its authorised counterpart. That comparison is stated on
 *  the page by `AccountAuthorityNote`, which sits below the grid rather than inside this card:
 *  in a half-width column the monospaced tool name took a line of its own and broke the sentence.
 *
 *  The form is uncontrolled apart from the dirty check. The two values arrive from the server,
 *  the customer edits them in the DOM, and nothing re-renders per keystroke. `defaultValue` with
 *  a `key` tied to the account means a fresh account after a save re-mounts the inputs with the
 *  new values rather than leaving stale ones behind, which is the one thing an uncontrolled form
 *  usually gets wrong.
 */
export function AccountProfile({ user }: { user: SessionUser }) {
  const updateProfile = useUpdateProfile();
  const [dirty, setDirty] = React.useState(false);

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const fullName = String(form.get("full_name") ?? "").trim();
    const email = String(form.get("email") ?? "").trim();

    // Only what changed. PATCH is partial, and sending an unchanged email would run it through
    // the uniqueness check against every other account for no reason.
    const data: { full_name?: string; email?: string } = {};
    if (fullName !== (user.full_name ?? "")) data.full_name = fullName;
    if (email.toLowerCase() !== user.email.toLowerCase()) data.email = email;
    if (Object.keys(data).length === 0) return;

    updateProfile.mutate({ data }, { onSuccess: () => setDirty(false) });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Your details</CardTitle>
        <CardDescription>
          The name on your orders and the address you sign in with.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        <form
          key={`${user.id}-${user.email}-${user.full_name}`}
          onSubmit={submit}
          onChange={() => setDirty(true)}
          className="flex flex-col gap-6"
        >
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="account-name">Full name</FieldLabel>
              <Input
                id="account-name"
                name="full_name"
                autoComplete="name"
                defaultValue={user.full_name ?? ""}
                placeholder="Alice Weinstein"
              />
            </Field>

            <Field>
              <FieldLabel htmlFor="account-email">Email</FieldLabel>
              <Input
                id="account-email"
                name="email"
                type="email"
                autoComplete="email"
                spellCheck={false}
                required
                defaultValue={user.email}
                aria-invalid={updateProfile.isError}
              />
              <FieldDescription>
                This is your sign-in address. Changing it does not sign you out.
              </FieldDescription>
            </Field>
          </FieldGroup>

          <FormError error={updateProfile.error} />

          <div className="flex items-center gap-3">
            <Button type="submit" disabled={updateProfile.isPending || !dirty}>
              {updateProfile.isPending ? "Saving…" : "Save changes"}
            </Button>
            {updateProfile.isSuccess && !dirty ? (
              <span className="text-body-sm text-success-text" role="status">
                Saved.
              </span>
            ) : null}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
