"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { EmptyState, ErrorNotice, FormError, RowsSkeleton } from "@/components/storefront/states";
import { TotalsPanel } from "@/components/storefront/totals";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CartIcon, AuthorityIcon } from "@/components/ui/icon";
import { ProductImage } from "@/components/ui/product-image";
import { formatMoney } from "@/lib/money";
import { cartLines, useCart } from "@/lib/services/cart";
import { checkoutRequest, preferredAddressId, useCheckout } from "@/lib/services/checkout";
import { appliedPromo } from "@/lib/services/promos";
import { useAccount, useSession } from "@/lib/services/session";

export function CheckoutView() {
  const router = useRouter();
  const session = useSession();
  const signedIn = Boolean(session.data);
  const cart = useCart();
  const account = useAccount(signedIn);
  const checkout = useCheckout();

  const addresses = account.data?.addresses ?? [];
  const [addressId, setAddressId] = React.useState<number | null>(null);
  const chosen = preferredAddressId(addresses, addressId);

  // The order number only exists after the server has placed the order, so navigation happens on
  // the response rather than optimistically.
  React.useEffect(() => {
    if (checkout.data) router.push(`/orders/${checkout.data.number}`);
  }, [checkout.data, router]);

  if (session.isPending || cart.isPending) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Checkout</h1>
        <RowsSkeleton rows={4} label="Loading checkout" />
      </div>
    );
  }

  if (!signedIn) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Checkout</h1>
        <EmptyState
          icon={<AuthorityIcon />}
          title="Sign in to place your order."
          body="Your cart is kept, and signing in moves it onto your account."
          action={
            <div className="flex gap-2">
              <ButtonLink href="/login?next=/checkout">Sign in</ButtonLink>
              <ButtonLink href="/register?next=/checkout" variant="outline">
                Create account
              </ButtonLink>
            </div>
          }
        />
      </div>
    );
  }

  if (cart.isError) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Checkout</h1>
        <ErrorNotice
          error={cart.error}
          title="Your cart did not load."
          retry={() => void cart.refetch()}
        />
      </div>
    );
  }

  const lines = cartLines(cart.data);
  if (lines.length === 0) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Checkout</h1>
        <EmptyState
          icon={<CartIcon />}
          title="There is nothing to check out."
          body="Add something to the cart first."
          action={
            <ButtonLink href="/">Back to the shop</ButtonLink>
          }
        />
      </div>
    );
  }

  const promo = appliedPromo(cart.data);

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-page-title text-foreground">Checkout</h1>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <Card>
            <CardHeader>
              <CardTitle>Your order</CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="flex flex-col">
                {lines.map((line) => (
                  <li
                    key={line.id}
                    className="flex items-center gap-3 border-b border-border py-3 last:border-b-0"
                  >
                    <ProductImage
                      image={line.product.image}
                      className="size-10 aspect-square"
                      sizes="40px"
                    />
                    <span className="flex-1 text-body text-foreground">{line.product.name}</span>
                    <span className="text-body-sm text-foreground/75">x{line.qty}</span>
                    <span className="w-24 text-right font-mono text-body text-foreground">
                      {formatMoney(line.line_total)}
                    </span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Delivery</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {account.isPending ? (
                <RowsSkeleton rows={2} label="Loading your addresses" />
              ) : addresses.length === 0 ? (
                // `POST /checkout` takes an optional `address_id` and falls back to the customer's
                // default. There is no route to ADD an address in spec §3, so an account without
                // one is told the truth rather than shown a form that posts nowhere.
                <p className="text-body-sm text-foreground/85">
                  No address is on file for <strong>{session.data?.email}</strong>. The order can
                  still be placed; delivery details are collected afterwards.
                </p>
              ) : (
                <fieldset className="flex flex-col gap-2">
                  <legend className="sr-only">Delivery address</legend>
                  {addresses.map((address) => (
                    <label
                      key={address.id}
                      className="flex cursor-pointer items-start gap-3 rounded-control border border-border px-3 py-2 has-[:checked]:border-primary has-[:checked]:bg-accent"
                    >
                      <input
                        type="radio"
                        name="address"
                        className="mt-1 accent-[var(--primary)]"
                        checked={chosen === address.id}
                        onChange={() => setAddressId(address.id)}
                      />
                      <span className="flex flex-col gap-0.5 text-body-sm">
                        <span className="text-foreground">
                          {address.line1}
                          {address.line2 ? `, ${address.line2}` : ""}
                        </span>
                        <span className="text-foreground/75">
                          {address.city}, {address.postcode}, {address.country}
                        </span>
                        {address.is_default ? (
                          <span className="text-caption text-foreground/60">Default address</span>
                        ) : null}
                      </span>
                    </label>
                  ))}
                </fieldset>
              )}
              <p className="text-caption text-foreground/70">
                Payment is simulated, so placing the order does not charge anything.
              </p>
            </CardContent>
          </Card>
        </div>

        <Card className="h-fit lg:sticky lg:top-20">
          <CardHeader>
            <CardTitle>Summary</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            {promo ? (
              <div className="flex items-center gap-2">
                <Badge variant="success">Code applied</Badge>
                <span className="font-mono text-body-sm text-foreground">{promo.code}</span>
              </div>
            ) : null}
            <TotalsPanel totals={cart.data} />
            <FormError error={checkout.error} />
            <Button
              data-testid="checkout-submit"
              className="w-full"
              disabled={checkout.isPending || Boolean(checkout.data)}
              onClick={() =>
                checkout.mutate({ data: checkoutRequest(chosen) })
              }
            >
              {checkout.isPending
                ? "Placing your order…"
                : checkout.data
                  ? "Order placed"
                  : `Place order · ${formatMoney(cart.data.total)}`}
            </Button>
            <Link
              href="/cart"
              className="text-center text-body-sm text-link underline underline-offset-4"
            >
              Back to cart
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
