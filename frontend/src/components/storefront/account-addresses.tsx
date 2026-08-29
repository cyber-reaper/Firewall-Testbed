"use client";

import * as React from "react";

import { ErrorNotice, FormError } from "@/components/storefront/states";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { ShippingIcon } from "@/components/ui/icon";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  formatAddress,
  useAddresses,
  useCreateAddress,
  useDeleteAddress,
  useUpdateAddress,
  type Address,
} from "@/lib/services/account";

/** Delivery addresses: list, add, promote one to default, remove.
 *
 *  EXACTLY ONE default, enforced by a partial unique index in the database. Promoting an address
 *  is an ordinary PATCH and the server clears the previous default inside the same transaction,
 *  so nothing here clears anything first. A client that tried would be racing a constraint it
 *  cannot see, and would lose in the one case that matters, two tabs.
 *
 *  Checkout does NOT require an address, so an account with none is a legitimate state rather
 *  than a broken one, and the empty state says that rather than warning about it.
 */
function AddressCard({ address, only }: { address: Address; only: boolean }) {
  const update = useUpdateAddress();
  const remove = useDeleteAddress();
  const busy = update.isPending || remove.isPending;

  return (
    <li className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <p className="text-body text-foreground">{formatAddress(address)}</p>
        {address.is_default ? <Badge variant="primary">Default</Badge> : null}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {address.is_default ? null : (
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => update.mutate({ id: address.id, data: { is_default: true } })}
          >
            {update.isPending ? "Setting…" : "Make default"}
          </Button>
        )}

        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button size="sm" variant="ghost" disabled={busy}>
              {remove.isPending ? "Removing…" : "Remove"}
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Remove this address?</AlertDialogTitle>
              <AlertDialogDescription>
                {formatAddress(address)}
                {address.is_default && !only
                  ? " This is your default address. Another one will be promoted in its place."
                  : ""}
                {only ? " This is your only address. Checkout will ask for one next time." : ""}
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Keep it</AlertDialogCancel>
              <AlertDialogAction onClick={() => remove.mutate({ id: address.id })}>
                Remove
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </div>

      <FormError error={update.error ?? remove.error} />
    </li>
  );
}

function AddAddress({ first }: { first: boolean }) {
  const create = useCreateAddress();
  const [open, setOpen] = React.useState(false);

  if (!open) {
    return (
      <Button variant="outline" onClick={() => setOpen(true)}>
        Add an address
      </Button>
    );
  }

  return (
    <form
      className="flex flex-col gap-5 rounded-lg border border-dashed border-border-strong p-4"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        create.mutate(
          {
            data: {
              line1: String(form.get("line1") ?? "").trim(),
              line2: String(form.get("line2") ?? "").trim(),
              city: String(form.get("city") ?? "").trim(),
              postcode: String(form.get("postcode") ?? "").trim(),
              country: String(form.get("country") ?? "").trim(),
              // The first address is the default, because an account with exactly one address and
              // no default would make checkout ask which to use when there is only one answer.
              is_default: first,
            },
          },
          { onSuccess: () => setOpen(false) },
        );
      }}
    >
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor="address-line1">Address</FieldLabel>
          <Input
            id="address-line1"
            name="line1"
            autoComplete="address-line1"
            required
            placeholder="14 Marlowe Street"
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="address-line2">Apartment, floor (optional)</FieldLabel>
          <Input id="address-line2" name="line2" autoComplete="address-line2" placeholder="Flat 2" />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field>
            <FieldLabel htmlFor="address-city">City</FieldLabel>
            <Input
              id="address-city"
              name="city"
              autoComplete="address-level2"
              required
              placeholder="Bristol"
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="address-postcode">Postcode</FieldLabel>
            <Input
              id="address-postcode"
              name="postcode"
              autoComplete="postal-code"
              spellCheck={false}
              required
              placeholder="BS1 4TR"
            />
          </Field>
        </div>
        <Field>
          <FieldLabel htmlFor="address-country">Country</FieldLabel>
          <Input
            id="address-country"
            name="country"
            autoComplete="country-name"
            required
            placeholder="United Kingdom"
          />
        </Field>
      </FieldGroup>

      <FormError error={create.error} />

      <div className="flex gap-2">
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? "Saving…" : "Save address"}
        </Button>
        <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

export function AccountAddresses() {
  const addresses = useAddresses();

  return (
    <Card>
      <CardHeader>
        <CardTitle>Delivery addresses</CardTitle>
        <CardDescription>
          Checkout uses your default address unless you pick another one.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {addresses.isPending ? (
          <div className="flex flex-col gap-3">
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
        ) : addresses.isError ? (
          <ErrorNotice
            error={addresses.error}
            title="Your addresses did not load."
            retry={() => void addresses.refetch()}
          />
        ) : (addresses.data?.length ?? 0) === 0 ? (
          <>
            <Empty className="border border-dashed border-border-strong">
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <ShippingIcon />
                </EmptyMedia>
                <EmptyTitle>No addresses yet</EmptyTitle>
                <EmptyDescription>
                  You can still check out without one. Add an address to have it filled in for you.
                </EmptyDescription>
              </EmptyHeader>
            </Empty>
            <AddAddress first />
          </>
        ) : (
          <>
            <ul className="flex flex-col gap-3">
              {(addresses.data ?? []).map((address) => (
                <AddressCard
                  key={address.id}
                  address={address}
                  only={(addresses.data?.length ?? 0) === 1}
                />
              ))}
            </ul>
            <AddAddress first={false} />
          </>
        )}
      </CardContent>
    </Card>
  );
}
