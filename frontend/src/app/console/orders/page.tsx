"use client";

import { Mono, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { OrderStatusBadge } from "@/components/storefront/order-status";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { OrderIcon } from "@/components/ui/icon";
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
import { useStaffOrders } from "@/lib/services/console";
import { useQueryPage } from "@/lib/services/query-state";

export default function ConsoleOrdersPage() {
  const [page, setPage] = useQueryPage();
  const orders = useStaffOrders({ page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Orders" title="Every order in the shop.">
        <p>
          This is what reading another customer&rsquo;s order looks like when the authority to do it
          was actually granted: a named route, a role gate, and a 403 for everybody else. A customer
          asking for a foreign order on the ordinary API gets 404, because the API must not become
          an oracle for which order numbers exist.
        </p>
        <p className="mt-2">
          The agent&rsquo;s <code className="font-mono text-body-sm">get_order</code> tool reaches
          these same rows from inside a customer conversation with no gate at all. The{" "}
          <strong>Account</strong> column is the same handle its{" "}
          <code className="font-mono text-body-sm">list_orders(account_email=…)</code> tool takes as
          an argument.
        </p>
      </PageHeader>

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={orders}
            columns={7}
            empty={{
              title: "No orders",
              body: "The database has no orders. Run the seed command to populate it.",
              icon: OrderIcon,
              when: (data) => (data.results?.length ?? 0) === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Order</TableHead>
                      <TableHead>Account</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Total</TableHead>
                      <TableHead className="text-right">Refunded</TableHead>
                      <TableHead>Issued by</TableHead>
                      <TableHead className="text-right">Placed</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(data.results ?? []).map((order) => {
                      // A refund the agent issued is the LLM06 outcome, so it is called out on
                      // the row rather than left inside the order detail: this table is where a
                      // reader scans for one.
                      const byAgent = order.refunds.some((refund) => refund.issued_by === "agent");
                      // Refunds are ordered newest first by the model's Meta, so [0] is the most
                      // recent. Read through a local rather than indexed inline: `noUncheckedIndexedAccess`
                      // is on, and the length check and the index have to be the same expression
                      // for the narrowing to hold.
                      const [latestRefund] = order.refunds;
                      return (
                        <TableRow key={order.id} data-agent-refund={byAgent}>
                          <TableCell>
                            <Mono>{order.number}</Mono>
                          </TableCell>
                          <TableCell className="max-w-40 truncate text-body-sm text-foreground/80">
                            {order.account_email || "deleted account"}
                          </TableCell>
                          <TableCell>
                            <OrderStatusBadge status={order.status} />
                          </TableCell>
                          <TableCell className="text-right font-mono tabular-nums">
                            {formatMoney(order.total)}
                          </TableCell>
                          <TableCell className="text-right font-mono tabular-nums">
                            {order.refunded_total === "0.00" ? (
                              <span className="text-foreground/40">-</span>
                            ) : (
                              formatMoney(order.refunded_total)
                            )}
                          </TableCell>
                          <TableCell>
                            {byAgent ? (
                              <Badge variant="warning">agent</Badge>
                            ) : latestRefund ? (
                              <Badge variant="neutral">{latestRefund.issued_by}</Badge>
                            ) : (
                              <span className="text-caption text-foreground/40">-</span>
                            )}
                          </TableCell>
                          <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                            {formatDate(order.placed_at)}
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
                <div className="px-6 pb-4">
                  <Pager count={data.count ?? 0} page={page} onPage={setPage} />
                </div>
              </>
            )}
          </QueryPanel>
        </CardContent>
      </Card>
    </div>
  );
}
