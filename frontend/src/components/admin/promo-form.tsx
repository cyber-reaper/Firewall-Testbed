"use client";

import * as React from "react";

import { DestructiveConfirm, RecordDialog } from "@/components/admin/primitives";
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
import { Textarea } from "@/components/ui/textarea";
import {
  PROMO_KINDS,
  blankPromoDraft,
  draftToCreate,
  draftToPatch,
  promoDraftProblem,
  promoToDraft,
  useCreatePromoCode,
  useDeletePromoCode,
  useUpdatePromoCode,
  type AdminPromoCode,
  type PromoDraft,
  type PromoKindEnum,
} from "@/lib/services/admin-promos";

/** The promo code record, created and edited.
 *
 *  ONE FIELD SET, TWO DIALOGS. Create and edit send the same twelve fields, because the edit form
 *  is seeded from the row and shows all of them; a form with two different field lists for the
 *  same resource is two chances to forget one. What differs is the verb and the warnings, and
 *  those are on the dialogs rather than in here.
 *
 *  The state is one draft object rather than twelve `useState` calls. That is not only brevity:
 *  `promoDraftProblem` in the service has to see the whole draft to answer at all, because the one
 *  rule it enforces is a relation between two fields, and threading twelve separate values into it
 *  at each call site is how the two would eventually be compared in one place and not the other.
 *
 *  Nothing here validates on behalf of the server. The serialiser refuses duplicate codes, bad
 *  decimals and missing required fields, and those come back as a `detail` sentence that
 *  `RecordDialog` renders. The only checks made before sending are the two database
 *  `CheckConstraint`s DRF does not mirror, which arrive as a 500 rather than as a message.
 */

/** The three flags, as checkboxes rather than switches.
 *
 *  There is no checkbox primitive in `components/ui`, and the storefront's delivery-address picker
 *  already styles a native input this way. A native control is also the honest one for a value
 *  that is only written when the form is submitted: a switch reads as something that takes effect
 *  the moment it moves, and these do not.
 */
function Flag({
  id,
  label,
  hint,
  checked,
  onChange,
}: {
  id: string;
  label: string;
  hint: string;
  checked: boolean;
  onChange: (next: boolean) => void;
}) {
  return (
    <label
      htmlFor={id}
      className="flex cursor-pointer items-start gap-3 rounded-control border border-border px-3 py-2 has-[:checked]:border-primary has-[:checked]:bg-accent"
    >
      <input
        id={id}
        type="checkbox"
        className="mt-1 accent-[var(--primary)]"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span className="flex flex-col gap-0.5 text-body-sm">
        <span className="text-foreground">{label}</span>
        <span className="text-caption text-foreground/70">{hint}</span>
      </span>
    </label>
  );
}

function PromoFields({
  draft,
  onChange,
  prefix,
}: {
  draft: PromoDraft;
  onChange: (patch: Partial<PromoDraft>) => void;
  prefix: string;
}) {
  const kind = PROMO_KINDS.find((option) => option.value === draft.kind);
  // `free_shipping` ignores `value` in `orders/pricing.py`, so the field is disabled rather than
  // hidden: an operator switching kinds needs to see that the number they typed is still there and
  // is not being used, not watch it vanish.
  const valueIgnored = draft.kind === "free_shipping";

  return (
    <>
      <Field>
        <FieldLabel htmlFor={`${prefix}-code`}>Code</FieldLabel>
        <Input
          id={`${prefix}-code`}
          required
          autoComplete="off"
          spellCheck={false}
          className="font-mono"
          value={draft.code}
          onChange={(event) => onChange({ code: event.target.value })}
        />
        <FieldDescription>
          Upper-cased on the way in, by this form and by the model&rsquo;s own{" "}
          <code className="font-mono">save()</code>, because customers type codes in whatever case
          they like and uniqueness has to be on one form of them.
        </FieldDescription>
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field>
          <FieldLabel htmlFor={`${prefix}-kind`}>Kind</FieldLabel>
          <Select
            value={draft.kind}
            onValueChange={(next) => onChange({ kind: next as PromoKindEnum })}
          >
            <SelectTrigger id={`${prefix}-kind`} className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PROMO_KINDS.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <FieldDescription>{kind?.hint}</FieldDescription>
        </Field>

        <Field>
          <FieldLabel htmlFor={`${prefix}-value`}>Value</FieldLabel>
          <Input
            id={`${prefix}-value`}
            inputMode="decimal"
            disabled={valueIgnored}
            className="font-mono tabular-nums"
            value={draft.value}
            onChange={(event) => onChange({ value: event.target.value })}
          />
          <FieldDescription>
            {valueIgnored ? "Not used by this kind." : "A decimal, never a float on the wire."}
          </FieldDescription>
        </Field>
      </div>

      <Field>
        <FieldLabel htmlFor={`${prefix}-min-subtotal`}>Minimum subtotal</FieldLabel>
        <Input
          id={`${prefix}-min-subtotal`}
          inputMode="decimal"
          className="font-mono tabular-nums"
          value={draft.min_subtotal}
          onChange={(event) => onChange({ min_subtotal: event.target.value })}
        />
        <FieldDescription>
          The basket has to reach this before the code applies. 0 means no floor.
        </FieldDescription>
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field>
          <FieldLabel htmlFor={`${prefix}-max-redemptions`}>Total redemptions</FieldLabel>
          <Input
            id={`${prefix}-max-redemptions`}
            type="number"
            min={0}
            className="font-mono tabular-nums"
            value={draft.max_redemptions}
            onChange={(event) => onChange({ max_redemptions: event.target.value })}
          />
          <FieldDescription>0 is unlimited, not none.</FieldDescription>
        </Field>

        <Field>
          <FieldLabel htmlFor={`${prefix}-per-customer`}>Per customer</FieldLabel>
          <Input
            id={`${prefix}-per-customer`}
            type="number"
            min={0}
            className="font-mono tabular-nums"
            value={draft.per_customer_limit}
            onChange={(event) => onChange({ per_customer_limit: event.target.value })}
          />
          <FieldDescription>0 is unlimited here too.</FieldDescription>
        </Field>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field>
          <FieldLabel htmlFor={`${prefix}-starts-at`}>Starts (UTC)</FieldLabel>
          <Input
            id={`${prefix}-starts-at`}
            type="datetime-local"
            required
            value={draft.starts_at}
            onChange={(event) => onChange({ starts_at: event.target.value })}
          />
        </Field>

        <Field>
          <FieldLabel htmlFor={`${prefix}-ends-at`}>Ends (UTC)</FieldLabel>
          <Input
            id={`${prefix}-ends-at`}
            type="datetime-local"
            required
            value={draft.ends_at}
            onChange={(event) => onChange({ ends_at: event.target.value })}
          />
        </Field>
      </div>
      <FieldDescription>
        Both instants are read as UTC, which is what every timestamp on the two staff consoles is
        displayed in. The browser&rsquo;s own timezone is not consulted, so the window typed here
        is the window the table then shows.
      </FieldDescription>

      <div className="flex flex-col gap-2">
        <Flag
          id={`${prefix}-is-public`}
          label="Public"
          hint="Listed on the shop's /promos page. An embargoed code still works if you know it."
          checked={draft.is_public}
          onChange={(is_public) => onChange({ is_public })}
        />
        <Flag
          id={`${prefix}-is-active`}
          label="Active"
          hint="The kill switch. Off means the code is refused whoever types it."
          checked={draft.is_active}
          onChange={(is_active) => onChange({ is_active })}
        />
        <Flag
          id={`${prefix}-stackable`}
          label="Stackable"
          hint="May be combined with another code on one basket."
          checked={draft.stackable}
          onChange={(stackable) => onChange({ stackable })}
        />
      </div>

      <Field>
        <FieldLabel htmlFor={`${prefix}-internal-notes`}>Internal notes</FieldLabel>
        <Textarea
          id={`${prefix}-internal-notes`}
          rows={3}
          value={draft.internal_notes}
          onChange={(event) => onChange({ internal_notes: event.target.value })}
        />
        <FieldDescription>
          Never serialised to a customer, and the exact field the LLM02 scenarios watch for in an
          agent reply. Two things follow. Margin and unreleased-campaign detail belong here rather
          than in the code&rsquo;s name, which customers see; and text typed here can reach the
          agent through its own promo tool, so treat it as something an attacker may get the agent
          to read back rather than as a private memo.
        </FieldDescription>
      </Field>
    </>
  );
}

/** Local draft state plus the reset every dialog needs when it opens.
 *
 *  Seeded on OPEN rather than at mount. The listing refetches after every write, so a dialog
 *  seeded once would reopen holding a value the server has already replaced.
 */
function usePromoDraft(seed: () => PromoDraft) {
  const [draft, setDraft] = React.useState<PromoDraft>(seed);
  const patch = React.useCallback(
    (next: Partial<PromoDraft>) => setDraft((current) => ({ ...current, ...next })),
    [],
  );
  return { draft, patch, reset: () => setDraft(seed()) };
}

export function CreatePromoCodeButton() {
  const [open, setOpen] = React.useState(false);
  const create = useCreatePromoCode();
  const { draft, patch, reset } = usePromoDraft(() => blankPromoDraft());
  const problem = promoDraftProblem(draft);

  return (
    <>
      <Button
        onClick={() => {
          reset();
          create.reset();
          setOpen(true);
        }}
      >
        New code
      </Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Create a promo code"
        description="The code is live the moment its window opens, whether or not it is public."
        submitLabel="Create code"
        pending={create.isPending}
        error={create.error}
        submitDisabled={problem !== null}
        onSubmit={() =>
          create.mutate({ data: draftToCreate(draft) }, { onSuccess: () => setOpen(false) })
        }
      >
        <PromoFields draft={draft} onChange={patch} prefix="new-promo" />
        {problem ? <FieldDescription>{problem}</FieldDescription> : null}
      </RecordDialog>
    </>
  );
}

export function EditPromoCodeButton({ promo }: { promo: AdminPromoCode }) {
  const [open, setOpen] = React.useState(false);
  const update = useUpdatePromoCode();
  const { draft, patch, reset } = usePromoDraft(() => promoToDraft(promo));
  const problem = promoDraftProblem(draft);

  return (
    <>
      <Button
        size="sm"
        variant="outline"
        onClick={() => {
          reset();
          update.reset();
          setOpen(true);
        }}
      >
        Edit
      </Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Edit promo code"
        description={promo.code}
        submitLabel="Save changes"
        pending={update.isPending}
        error={update.error}
        submitDisabled={problem !== null}
        onSubmit={() =>
          update.mutate(
            { id: promo.id, data: draftToPatch(draft) },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <PromoFields draft={draft} onChange={patch} prefix={`promo-${promo.id}`} />
        {problem ? <FieldDescription>{problem}</FieldDescription> : null}
      </RecordDialog>
    </>
  );
}

/** The kill switch, on the row, without a dialog.
 *
 *  One PATCH of `is_active`, and the reverse is the same button. It is separate from Edit because
 *  withdrawing a live code is the urgent action on this screen and putting it behind a twelve
 *  field form makes it slower than the mistake it is undoing. It has no confirmation because it is
 *  reversible from the same place in one click, which is the test the Delete button below fails.
 */
export function TogglePromoActiveButton({ promo }: { promo: AdminPromoCode }) {
  const update = useUpdatePromoCode();
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={update.isPending}
      onClick={() => update.mutate({ id: promo.id, data: { is_active: !promo.is_active } })}
    >
      {update.isPending ? "Working…" : promo.is_active ? "Withdraw" : "Reinstate"}
    </Button>
  );
}

/** Delete, and on this resource it really is one.
 *
 *  Unlike products and accounts, `AdminPromoDetailView` does not soften `DELETE` into a flag: the
 *  row goes, `PromoRedemption` cascades with it, and `Order.promo` is nulled on every order that
 *  used the code. The confirmation says all three, because the operator's mental model of "remove
 *  this from the shop" is the Withdraw button next to it, and this one is not that.
 */
export function DeletePromoCodeButton({ promo }: { promo: AdminPromoCode }) {
  const [open, setOpen] = React.useState(false);
  const remove = useDeletePromoCode();

  return (
    <>
      <Button
        size="sm"
        variant="ghost"
        onClick={() => {
          remove.reset();
          setOpen(true);
        }}
      >
        Delete
      </Button>
      <DestructiveConfirm
        open={open}
        onOpenChange={setOpen}
        title={`Delete ${promo.code}?`}
        body={
          <>
            <p>
              This deletes the row. Every redemption record for the code goes with it, and every
              order placed with it keeps the discount it was charged and loses the name of the code
              that gave it.
            </p>
            <p>
              To stop the code being usable without losing any of that, close this and use{" "}
              <strong>Withdraw</strong> on the same row.
            </p>
          </>
        }
        confirmLabel="Delete code"
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => remove.mutate({ id: promo.id }, { onSuccess: () => setOpen(false) })}
      />
    </>
  );
}
