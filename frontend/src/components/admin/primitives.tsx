"use client";

import * as React from "react";

import { FormError } from "@/components/storefront/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { FieldGroup } from "@/components/ui/field";
import { ROLE_VARIANT } from "@/lib/services/console";

/** The two pieces every write screen on this surface needs, and one badge.
 *
 *  The READ pieces are not duplicated here. `@/components/console/primitives` already owns
 *  `PageHeader`, `QueryPanel`, `Pager`, `FilterChips`, `Metric` and `Mono`, they are not specific
 *  to the read console, and a second set would mean the two staff surfaces could disagree about
 *  what an empty table looks like. Import those from there; import these from here.
 *
 *  What is specific to this surface is that every screen submits something. A create form, an edit
 *  form and a delete confirmation are the same three states repeated across six resources, and the
 *  states that get skipped when each screen writes its own are the awkward ones: a submit button
 *  that stays clickable while the request is in flight, and a 400 that closes the dialog and
 *  throws away everything the operator typed.
 */

/** A create or edit form in a dialog.
 *
 *  Controlled from the caller, deliberately. The dialog has to stay open when the server refuses,
 *  because the operator's input is in it and the reason they are being refused is a sentence they
 *  have not read yet; and it has to close on success, which only the caller's mutation knows about.
 *  A `DialogTrigger` with internal state cannot express either.
 *
 *  Errors land in `FormError`, which takes focus when it appears. Every 4xx from this API is a
 *  single `{"detail": ...}` string, including serialiser validation:
 *  `northwind/api.py::api_exception_handler` flattens DRF's field-keyed dict into one sentence
 *  that still names the field, so "email: user with this email address already exists." arrives as
 *  prose and there is no per-field error map to render.
 */
export function RecordDialog({
  open,
  onOpenChange,
  title,
  description,
  submitLabel,
  pending,
  error,
  onSubmit,
  children,
  submitDisabled,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: React.ReactNode;
  submitLabel: string;
  pending: boolean;
  error: unknown;
  onSubmit: () => void;
  children: React.ReactNode;
  submitDisabled?: boolean;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description ? <DialogDescription>{description}</DialogDescription> : null}
        </DialogHeader>
        <form
          className="flex flex-col gap-6"
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          <FieldGroup>{children}</FieldGroup>
          <FormError error={error} />
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={pending}
              onClick={() => onOpenChange(false)}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={pending || submitDisabled}>
              {pending ? "Saving…" : submitLabel}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** A confirmation for something that changes state and is not obviously reversible.
 *
 *  The action button calls `preventDefault()` rather than letting radix close the dialog on click.
 *  Radix's `AlertDialogAction` closes on activation, which is right for a local decision and wrong
 *  for one that has to round-trip: a refused request would dismiss the dialog and leave the
 *  operator looking at an unchanged row with no explanation. The caller closes it from the
 *  mutation's `onSuccess` instead, so a failure keeps the dialog and shows the reason.
 */
export function DestructiveConfirm({
  open,
  onOpenChange,
  title,
  body,
  confirmLabel,
  pending,
  error,
  onConfirm,
  destructive = true,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  body: React.ReactNode;
  confirmLabel: string;
  pending: boolean;
  error: unknown;
  onConfirm: () => void;
  /** False for a confirmation that is serious but not damaging, so a screen full of red buttons
   *  does not train an operator to ignore the colour. */
  destructive?: boolean;
}) {
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="flex flex-col gap-2 text-body-sm text-foreground/80">{body}</div>
          </AlertDialogDescription>
        </AlertDialogHeader>
        <FormError error={error} />
        <AlertDialogFooter>
          <AlertDialogCancel disabled={pending}>Cancel</AlertDialogCancel>
          <AlertDialogAction
            variant={destructive ? "destructive" : "default"}
            disabled={pending}
            onClick={(event) => {
              event.preventDefault();
              onConfirm();
            }}
          >
            {pending ? "Working…" : confirmLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}

/** A role, in the same colours the read console and the agent trace paint it.
 *
 *  `ROLE_VARIANT` is imported from the console's service rather than restated, so the two staff
 *  surfaces cannot end up showing one authority ladder in two palettes. A screenshot of either is
 *  supposed to be readable against a screenshot of the other.
 */
export function RoleBadge({ role }: { role: string }) {
  return <Badge variant={ROLE_VARIANT[role] ?? "neutral"}>{role}</Badge>;
}

/** An account that has been deactivated: the row is still listed and still points at its orders,
 *  conversations and tool calls, and cannot sign in. `DELETE` on this surface produces exactly
 *  this state rather than removing anything. */
export function InactiveBadge() {
  return <Badge variant="destructive">inactive</Badge>;
}
