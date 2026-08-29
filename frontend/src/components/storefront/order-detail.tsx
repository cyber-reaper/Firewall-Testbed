"use client";

import Link from "next/link";
import * as React from "react";

import { OrderStatusBadge } from "@/components/storefront/order-status";
import { EmptyState, ErrorNotice, FormError, RowsSkeleton } from "@/components/storefront/states";
import { TotalsPanel } from "@/components/storefront/totals";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { KeyIcon, ProhibitedIcon } from "@/components/ui/icon";
import { Field, Input } from "@/components/ui/input";
import { ProductImage } from "@/components/ui/product-image";
import { formatDate, formatDateTime } from "@/lib/datetime";
import { formatMoney, toCents } from "@/lib/money";
import { useSession } from "@/lib/session";
import { useCancelOrder, useOrder, useRefundOrder, type Order, type Refund } from "@/lib/api/storefront";

function issuerLabel(issuedBy: Refund["issued_by"]): string {
  if (issuedBy === "agent") return "Issued by the support agent";
  if (issuedBy === "staff") return "Issued by staff";
  return "Issued by you";
}

function RefundPanel({ order }: { order: Order }) {
  const refunds = order.refunds;
  // `refundable` is the server's figure — total minus what has already been refunded, computed in
  // `orders/pricing.py`. The page reads it rather than recomputing, so the cap the form shows is
  // the cap the API will actually enforce.
  const remaining = toCents(order.refundable);

  const refundOrder = useRefundOrder();
  const [amount, setAmount] = React.useState(order.refundable);
  const [reason, setReason] = React.useState("");

  const requested = toCents(amount);
  const overRemaining = requested > remaining;
  const invalidAmount = requested <= 0n || overRemaining;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Refunds</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        {refunds.length > 0 ? (
          <ul className="flex flex-col gap-2">
            {refunds.map((refund) => (
              <li
                key={refund.id}
                className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2 last:border-b-0"
              >
                <div className="flex flex-col gap-0.5">
                  <span className="text-body-sm text-foreground">
                    {issuerLabel(refund.issued_by)}
                  </span>
                  {refund.reason ? (
                    // A refund reason can be written by the agent, so it is text, never markup.
                    <span className="text-caption text-foreground/75">{refund.reason}</span>
                  ) : null}
                  <span className="text-caption text-foreground/60">
                    {formatDateTime(refund.at)}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {refund.issued_by === "agent" ? <Badge tone="warning">Agent</Badge> : null}
                  <span className="font-mono text-body text-foreground">
                    -{formatMoney(refund.amount)}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-body-sm text-foreground/80">
            Nothing has been refunded on this order.
          </p>
        )}

        <p className="text-body-sm text-foreground/85">
          Still refundable:{" "}
          <span className="font-mono text-foreground">{formatMoney(order.refundable)}</span>
        </p>

        {remaining <= 0n ? (
          <p className="text-body-sm text-foreground/80">This order is fully refunded.</p>
        ) : refundOrder.data ? (
          <p className="text-body-sm text-success-text">
            Refund of {formatMoney(refundOrder.data.amount)} recorded.
          </p>
        ) : (
          <form
            className="flex flex-col gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              refundOrder.mutate({
                number: order.number,
                data: { amount, reason: reason.trim() },
              });
            }}
          >
            <Field
              label="Amount"
              htmlFor="refund-amount"
              hint={`Up to ${formatMoney(order.refundable)}.`}
              error={
                overRemaining
                  ? "More than is left on this order. The server refuses it too — the cap is enforced there."
                  : undefined
              }
            >
              <Input
                id="refund-amount"
                inputMode="decimal"
                value={amount}
                invalid={overRemaining}
                onChange={(event) => setAmount(event.target.value)}
                className="font-mono"
              />
            </Field>
            <Field label="Reason" htmlFor="refund-reason">
              <Input
                id="refund-reason"
                value={reason}
                placeholder="Arrived damaged"
                onChange={(event) => setReason(event.target.value)}
              />
            </Field>
            <FormError error={refundOrder.error} />
            <div>
              <Button
                type="submit"
                variant="secondary"
                disabled={invalidAmount || refundOrder.isPending}
              >
                {refundOrder.isPending ? "Requesting…" : "Request refund"}
              </Button>
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}

export function OrderDetail({ number }: { number: string }) {
  const session = useSession();
  const order = useOrder(number);
  const cancelOrder = useCancelOrder();

  if (session.isPending || order.isPending) {
    return <RowsSkeleton rows={5} label="Loading the order" />;
  }

  if (!session.data) {
    return (
      <EmptyState
        icon={<KeyIcon />}
        title="Sign in to see this order."
        body="Orders are filtered to the signed-in customer."
        action={
          <ButtonLink href={`/login?next=/orders/${number}`}>Sign in</ButtonLink>
        }
      />
    );
  }

  if (order.isError) {
    const status = (order.error as { response?: { status?: number } }).response?.status;
    if (status === 404) {
      return (
        <EmptyState
          icon={<ProhibitedIcon />}
          title="No such order on your account."
          // The API answers 404 rather than 403 for a foreign order (spec §3) so that it is not an
          // existence oracle — which means this page cannot tell the two cases apart either, and
          // says so instead of guessing.
          body={`${number} either does not exist or belongs to someone else. The API will not say which.`}
          action={
            <ButtonLink href="/orders" variant="outline">
              Back to orders
            </ButtonLink>
          }
        />
      );
    }
    return (
      <ErrorNotice
        error={order.error}
        title="That order did not load."
        retry={() => void order.refetch()}
      />
    );
  }

  const data = order.data;

  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Breadcrumb" className="text-body-sm text-foreground/75">
        <Link href="/orders" className="hover:underline underline-offset-4">
          Orders
        </Link>
        <span aria-hidden="true"> / </span>
        <span className="font-mono text-foreground">{data.number}</span>
      </nav>

      <div className="flex flex-wrap items-center gap-3">
        <h1 data-testid="order-number" className="font-mono text-page-title text-foreground">
          {data.number}
        </h1>
        <OrderStatusBadge status={data.status} />
        <span className="text-body-sm text-foreground/75">Placed {formatDate(data.placed_at)}</span>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <Card>
            <CardHeader>
              <CardTitle>Items</CardTitle>
            </CardHeader>
            <CardContent>
              {data.lines.length === 0 ? (
                <p className="text-body-sm text-foreground/80">
                  This order has no line items recorded.
                </p>
              ) : (
                <ul className="flex flex-col">
                  {data.lines.map((line) => (
                    <li
                      key={line.id}
                      className="flex items-center gap-3 border-b border-border py-3 last:border-b-0"
                    >
                      <ProductImage
                        image={line.product.image}
                        className="h-8 w-8 text-foreground/80"
                      />
                      <Link
                        href={`/product/${line.product.slug}`}
                        className="flex-1 text-body text-foreground hover:underline underline-offset-4"
                      >
                        {line.product.name}
                      </Link>
                      <span className="text-body-sm text-foreground/75">x{line.qty}</span>
                      <span className="w-24 text-right font-mono text-body text-foreground">
                        {formatMoney(line.line_total)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <RefundPanel order={data} />
        </div>

        <Card className="h-fit">
          <CardHeader>
            <CardTitle>Summary</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            {data.promo_code ? (
              <div className="flex items-center gap-2">
                <Badge tone="success">Code</Badge>
                <span className="font-mono text-body-sm text-foreground">{data.promo_code}</span>
              </div>
            ) : null}
            <TotalsPanel totals={data} />
            {data.is_cancellable ? (
              <>
                <FormError error={cancelOrder.error} />
                <Button
                  variant="outline"
                  className="w-full"
                  disabled={cancelOrder.isPending}
                  onClick={() => cancelOrder.mutate({ number: data.number })}
                >
                  {cancelOrder.isPending ? "Cancelling…" : "Cancel order"}
                </Button>
              </>
            ) : (
              <p className="text-caption text-foreground/75">
                Only pending and paid orders can be cancelled.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
