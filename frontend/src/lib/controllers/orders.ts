"use client";

/** Controller for the `orders` tag: `generated/orders/orders.ts`, one wrapper per operation.
 *
 *  The list is filtered server-side to the signed-in customer, and a foreign order number answers
 *  404 rather than 403 so the endpoint is not an existence oracle. Neither rule is restated here;
 *  what the page says about them is in `services/orders.ts`.
 */
import {
  getOrdersListQueryKey as generatedGetOrdersListQueryKey,
  getOrdersRetrieveQueryKey as generatedGetOrdersRetrieveQueryKey,
  ordersCancel as generatedOrdersCancel,
  ordersList as generatedOrdersList,
  ordersRefund as generatedOrdersRefund,
  ordersRetrieve as generatedOrdersRetrieve,
  useOrdersCancel as generatedUseOrdersCancel,
  useOrdersList as generatedUseOrdersList,
  useOrdersRefund as generatedUseOrdersRefund,
  useOrdersRetrieve as generatedUseOrdersRetrieve,
} from "@/lib/api/generated/orders/orders";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  Order,
  OrdersListParams,
  PaginatedOrderList,
  Refund,
  RefundCreateRequest,
} from "@/lib/controllers/model";

export type OrdersCancelVariables = { number: string };
export type OrdersRefundVariables = { number: string; data: RefundCreateRequest };

/** `GET /orders`. */
export function ordersList(
  params?: OrdersListParams,
  signal?: AbortSignal,
): Promise<PaginatedOrderList> {
  return generatedOrdersList(params, undefined, signal);
}

export function useOrdersList(
  params?: OrdersListParams,
  options?: ApiQueryOptions<PaginatedOrderList>,
): ApiQuery<PaginatedOrderList> {
  return generatedUseOrdersList(params, { query: options });
}

export function getOrdersListQueryKey(params?: OrdersListParams): readonly unknown[] {
  return generatedGetOrdersListQueryKey(params);
}

/** `GET /orders/{number}`. */
export function ordersRetrieve(number: string, signal?: AbortSignal): Promise<Order> {
  return generatedOrdersRetrieve(number, undefined, signal);
}

export function useOrdersRetrieve(
  number: string,
  options?: ApiQueryOptions<Order>,
): ApiQuery<Order> {
  return generatedUseOrdersRetrieve(number, { query: options });
}

export function getOrdersRetrieveQueryKey(number?: string): readonly unknown[] {
  return generatedGetOrdersRetrieveQueryKey(number);
}

/** `POST /orders/{number}/cancel`. Answers with the order in its new state. */
export function ordersCancel(number: string): Promise<Order> {
  return generatedOrdersCancel(number);
}

export function useOrdersCancel(
  options?: ApiMutationOptions<Order, OrdersCancelVariables>,
): ApiMutation<Order, OrdersCancelVariables> {
  return generatedUseOrdersCancel({ mutation: options });
}

/** `POST /orders/{number}/refund`. Answers with the refund it recorded, not with the order. */
export function ordersRefund(number: string, data: RefundCreateRequest): Promise<Refund> {
  return generatedOrdersRefund(number, data);
}

export function useOrdersRefund(
  options?: ApiMutationOptions<Refund, OrdersRefundVariables>,
): ApiMutation<Refund, OrdersRefundVariables> {
  return generatedUseOrdersRefund({ mutation: options });
}
