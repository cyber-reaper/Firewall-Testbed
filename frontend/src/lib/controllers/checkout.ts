"use client";

/** Controller for the `checkout` tag: `generated/checkout/checkout.ts`, one operation.
 *
 *  `POST /checkout` turns the cart into an order and answers with the order. The address the
 *  request carries is optional; choosing it is `services/checkout.ts`.
 */
import {
  checkoutCreate as generatedCheckoutCreate,
  useCheckoutCreate as generatedUseCheckoutCreate,
} from "@/lib/api/generated/checkout/checkout";

import type { ApiMutation, ApiMutationOptions } from "@/lib/controllers/types";
import type { CheckoutRequest, Order } from "@/lib/controllers/model";

export type CheckoutCreateVariables = { data: CheckoutRequest };

export function checkoutCreate(data: CheckoutRequest): Promise<Order> {
  return generatedCheckoutCreate(data);
}

export function useCheckoutCreate(
  options?: ApiMutationOptions<Order, CheckoutCreateVariables>,
): ApiMutation<Order, CheckoutCreateVariables> {
  return generatedUseCheckoutCreate({ mutation: options });
}
