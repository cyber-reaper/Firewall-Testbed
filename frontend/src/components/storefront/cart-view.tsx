"use client";

import Link from "next/link";

import { PromoForm } from "@/components/storefront/promo-form";
import { EmptyState, ErrorNotice, FormError, RowsSkeleton } from "@/components/storefront/states";
import { TotalsPanel } from "@/components/storefront/totals";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CartIcon } from "@/components/ui/icon";
import { ProductImage } from "@/components/ui/product-image";
import { centsToDecimalString, formatMoney, toCents } from "@/lib/money";
import { useCart, useRemoveCartLine, useUpdateCartLine, type CartLine } from "@/lib/api/storefront";

/** Free shipping starts at 50.00 (spec §3). The threshold is repeated here only to tell a
 *  customer how far off they are — the charge itself is whatever the server put on the cart. */
const FREE_SHIPPING_FROM = 5000n;

/** The cart-line quantity control tops out here. `ProductBrief` on a cart line carries no stock
 *  figure — the server rejects an over-order on its own — so the picker offers a sane range
 *  rather than pretending to know the shelf. */
const MAX_PICKER_QTY = 10;

function shippingNote(subtotal: string): string {
  const short = FREE_SHIPPING_FROM - toCents(subtotal);
  if (short <= 0n) return "Shipping is free on this order.";
  return `Add ${formatMoney(centsToDecimalString(short))} more for free shipping.`;
}

function LineRow({ line }: { line: CartLine }) {
  const updateLine = useUpdateCartLine();
  const removeLine = useRemoveCartLine();
  const busy = updateLine.isPending || removeLine.isPending;
  const maximum = Math.max(line.qty, MAX_PICKER_QTY);

  return (
    <li
      data-testid="cart-line"
      className="flex flex-wrap items-center gap-4 border-b border-border py-4 last:border-b-0"
    >
      <ProductImage image={line.product.image} className="h-10 w-10 text-foreground/80" />

      <div className="flex min-w-40 flex-1 flex-col gap-0.5">
        <Link
          href={`/product/${line.product.slug}`}
          className="text-body font-medium text-foreground hover:underline underline-offset-4"
        >
          {line.product.name}
        </Link>
        <span className="font-mono text-caption text-foreground/70">
          {line.product.sku} · {formatMoney(line.unit_price)} each
        </span>
      </div>

      <div className="flex items-center gap-2">
        <label htmlFor={`qty-${line.id}`} className="sr-only">
          Quantity of {line.product.name}
        </label>
        <select
          id={`qty-${line.id}`}
          value={line.qty}
          disabled={busy}
          onChange={(event) =>
            updateLine.mutate({ lineId: line.id, data: { qty: Number(event.target.value) } })
          }
          className="rounded-control border border-input bg-field px-2 py-1.5 text-body-sm text-foreground focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)] disabled:opacity-60"
        >
          {Array.from({ length: maximum }, (_, index) => index + 1).map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        <span className="w-20 text-right font-mono text-body text-foreground">
          {formatMoney(line.line_total)}
        </span>
        <Button
          size="sm"
          variant="ghost"
          disabled={busy}
          aria-label={`Remove ${line.product.name}`}
          onClick={() => removeLine.mutate({ lineId: line.id })}
        >
          Remove
        </Button>
      </div>

      <div className="w-full">
        <FormError error={updateLine.error ?? removeLine.error} />
      </div>
    </li>
  );
}

export function CartView() {
  const cart = useCart();

  if (cart.isPending) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Your cart</h1>
        <RowsSkeleton rows={3} label="Loading your cart" />
      </div>
    );
  }

  if (cart.isError) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Your cart</h1>
        <ErrorNotice
          error={cart.error}
          title="Your cart did not load."
          retry={() => void cart.refetch()}
        />
      </div>
    );
  }

  const lines = cart.data.lines ?? [];

  if (lines.length === 0) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Your cart</h1>
        <EmptyState
          icon={<CartIcon />}
          title="Nothing in the cart yet."
          body="Browse the catalogue, or ask the support agent to find something for you."
          action={
            <div className="flex gap-2">
              <ButtonLink href="/">Start shopping</ButtonLink>
              <ButtonLink href="/support" variant="outline">
                Ask the agent
              </ButtonLink>
            </div>
          }
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-page-title text-foreground">Your cart</h1>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Card>
          <CardContent className="pt-2">
            <ul className="flex flex-col">
              {lines.map((line) => (
                <LineRow key={line.id} line={line} />
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card className="h-fit">
          <CardHeader>
            <CardTitle>Summary</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            <PromoForm cart={cart.data} />
            <TotalsPanel totals={cart.data} note={shippingNote(cart.data.subtotal)} />
            <ButtonLink href="/checkout" className="w-full justify-center" data-testid="cart-checkout">
              Checkout
            </ButtonLink>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
