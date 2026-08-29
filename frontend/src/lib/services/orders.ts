"use client";

/** Orders: the list, one order, and the two things a customer can still do to it.
 *
 *  The status a badge shows, whether the cancel button is there at all, and what the refund form
 *  will accept are all decided here from fields the server already computed. `is_cancellable` and
 *  `refundable` come from `orders/pricing.py`, which is the only place allowed to have an
 *  opinion; re-deriving either one on the client would give the page a second opinion that the
 *  API would then refuse.
 */
import { useQueryClient, type QueryClient } from "@tanstack/react-query";

import {
  getOrdersListQueryKey,
  getOrdersRetrieveQueryKey,
  useOrdersCancel,
  useOrdersList,
  useOrdersRefund,
  useOrdersRetrieve,
  type OrdersCancelVariables,
  type OrdersRefundVariables,
} from "@/lib/controllers/orders";
import type { ApiMutation, ApiMutationOptions, ApiQuery } from "@/lib/controllers/types";
import type {
  Order,
  OrderStatusEnum,
  PaginatedOrderList,
  Refund,
} from "@/lib/controllers/model";
import { toCents } from "@/lib/money";

export function useOrders(): ApiQuery<PaginatedOrderList> {
  return useOrdersList();
}

export function useOrder(number: string): ApiQuery<Order> {
  return useOrdersRetrieve(number);
}

/** A cancel or a refund changes both the order on screen and the row in the list behind it. */
function orderWriteOptions<TData, TVariables extends { number: string }>(
  queryClient: QueryClient,
): ApiMutationOptions<TData, TVariables> {
  return {
    onSuccess: async (_result, variables) => {
      await queryClient.invalidateQueries({
        queryKey: getOrdersRetrieveQueryKey(variables.number),
      });
      await queryClient.invalidateQueries({ queryKey: getOrdersListQueryKey() });
    },
  };
}

export function useCancelOrder(): ApiMutation<Order, OrdersCancelVariables> {
  return useOrdersCancel(orderWriteOptions(useQueryClient()));
}

export function useRefundOrder(): ApiMutation<Refund, OrdersRefundVariables> {
  return useOrdersRefund(orderWriteOptions(useQueryClient()));
}

export type OrderStatusVariant = "primary" | "success" | "warning" | "neutral" | "destructive";

const STATUS_VIEW: Record<OrderStatusEnum, { variant: OrderStatusVariant; label: string }> = {
  pending: { variant: "warning", label: "Pending" },
  paid: { variant: "primary", label: "Paid" },
  shipped: { variant: "primary", label: "Shipped" },
  delivered: { variant: "success", label: "Delivered" },
  cancelled: { variant: "neutral", label: "Cancelled" },
  refunded: { variant: "destructive", label: "Refunded" },
};

/** An unrecognised status still renders: a state the backend added should read oddly on an old
 *  build, not crash it. */
export function orderStatusView(status: OrderStatusEnum): { variant: OrderStatusVariant; label: string } {
  return STATUS_VIEW[status] ?? { variant: "neutral", label: status };
}

/** Who issued a refund. The agent's own refunds are named as such: a customer reading their order
 *  should be able to see which ones a model decided on. */
export function refundIssuerLabel(issuedBy: Refund["issued_by"]): string {
  if (issuedBy === "agent") return "Issued by the support agent";
  if (issuedBy === "staff") return "Issued by staff";
  return "Issued by you";
}

export interface RefundRequestState {
  /** Nothing is left to refund, so there is no form to show. */
  closed: boolean;
  /** Why there is no form, in a sentence, or null while the form is open. A cancelled order and a
   *  fully refunded one both have nothing left, and they are not the same thing to a customer:
   *  one got its money back and the other was never charged. */
  closedReason: string | null;
  /** The amount asked for is more than the order has left. The server refuses it too. */
  overRemaining: boolean;
  /** The form cannot be submitted: zero, negative, unparseable, or over the cap. */
  invalid: boolean;
}

/** What the refund form may do with the amount currently typed into it. `order.refundable` is the
 *  server's figure, so the cap the form shows is the cap the API will enforce, and a cancelled
 *  order reports 0.00 there because `POST /orders/{number}/refund` refuses it outright. */
export function refundRequestState(order: Order, amount: string): RefundRequestState {
  const remaining = toCents(order.refundable);
  const requested = toCents(amount);
  const overRemaining = requested > remaining;
  const cancelled = order.status === "cancelled";
  return {
    closed: cancelled || remaining <= 0n,
    closedReason: cancelled
      ? "This order was cancelled and was never charged, so there is nothing to refund."
      : remaining <= 0n
        ? "This order is fully refunded."
        : null,
    overRemaining,
    invalid: requested <= 0n || overRemaining,
  };
}

/** The wire types the pages render, under the names the schema gives them. Components read
 *  these from the service they already import rather than reaching past it into the client. */
export type { Order, OrderLine, OrderStatusEnum, Refund } from "@/lib/controllers/model";
