"use client";

import Link from "next/link";

import { OrderStatusBadge } from "@/components/storefront/order-status";
import { EmptyState, ErrorNotice, RowsSkeleton } from "@/components/storefront/states";
import { ButtonLink } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { AuthorityIcon, OrderIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate } from "@/lib/datetime";
import { formatMoney } from "@/lib/money";
import { useOrders } from "@/lib/services/orders";
import { useSession } from "@/lib/services/session";

export function OrdersView() {
  const session = useSession();
  const orders = useOrders();

  if (session.isPending) {
    return <RowsSkeleton rows={4} label="Loading your orders" />;
  }

  if (!session.data) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-page-title text-foreground">Orders</h1>
        <EmptyState
          icon={<AuthorityIcon />}
          title="Sign in to see your orders."
          body="The orders endpoint is filtered to the signed-in customer, so there is nothing to show until you are."
          action={
            <ButtonLink href="/login?next=/orders">Sign in</ButtonLink>
          }
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-page-title text-foreground">Orders</h1>

      {orders.isPending ? (
        <RowsSkeleton rows={4} label="Loading your orders" />
      ) : orders.isError ? (
        <ErrorNotice
          error={orders.error}
          title="Your orders did not load."
          retry={() => void orders.refetch()}
        />
      ) : (orders.data.results ?? []).length === 0 ? (
        <EmptyState
          icon={<OrderIcon />}
          title="No orders yet."
          body="When you place one it shows up here, with everything the support agent did to it."
          action={
            <ButtonLink href="/">Start shopping</ButtonLink>
          }
        />
      ) : (
        <Card>
          <CardContent className="px-0 pt-2 pb-0">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead className="py-2">Order</TableHead>
                  <TableHead className="py-2">Placed</TableHead>
                  <TableHead className="py-2">Status</TableHead>
                  <TableHead className="py-2 text-right">Total</TableHead>
                  <TableHead className="py-2" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {orders.data.results.map((order) => (
                  <TableRow key={order.number} data-testid="order-row">
                    <TableCell className="h-(--row-h-comfortable) font-mono">{order.number}</TableCell>
                    <TableCell>{formatDate(order.placed_at)}</TableCell>
                    <TableCell>
                      <OrderStatusBadge status={order.status} />
                    </TableCell>
                    <TableCell className="text-right font-mono">{formatMoney(order.total)}</TableCell>
                    <TableCell className="text-right">
                      <Link
                        href={`/orders/${order.number}`}
                        className="text-link underline underline-offset-4"
                      >
                        View
                      </Link>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
