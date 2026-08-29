"use client";

/** Turning a cart into an order.
 *
 *  `POST /checkout` takes an optional `address_id` and falls back to the customer's default, and
 *  spec section 3 has no route for ADDING an address, so an account with none still checks out.
 *  Both of those are decisions this file makes on the page's behalf.
 */
import { useQueryClient } from "@tanstack/react-query";

import { getCartRetrieveQueryKey } from "@/lib/controllers/cart";
import { useCheckoutCreate, type CheckoutCreateVariables } from "@/lib/controllers/checkout";
import { getOrdersListQueryKey } from "@/lib/controllers/orders";
import type { ApiMutation } from "@/lib/controllers/types";
import type { Address, CheckoutRequest, Order } from "@/lib/controllers/model";
import { sessionKeys } from "@/lib/services/session";

export function useCheckout(): ApiMutation<Order, CheckoutCreateVariables> {
  const queryClient = useQueryClient();
  return useCheckoutCreate({
    // Placing an order empties the cart and adds a row to the order list. Nothing on screen may
    // still be showing the state from before it did.
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: sessionKeys.cart });
      await queryClient.invalidateQueries({ queryKey: getCartRetrieveQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getOrdersListQueryKey() });
    },
  });
}

/** Which address the form should have selected: the customer's choice if they made one, then the
 *  default, then the first on file, and null for an account with none. */
export function preferredAddressId(
  addresses: readonly Address[],
  chosen: number | null,
): number | null {
  if (chosen !== null) return chosen;
  return addresses.find((address) => address.is_default)?.id ?? addresses[0]?.id ?? null;
}

/** The request body for the chosen address. An account with no address on file posts an empty
 *  body and lets the server decide, rather than sending `address_id: null`. */
export function checkoutRequest(addressId: number | null): CheckoutRequest {
  return addressId === null ? {} : { address_id: addressId };
}

/** The wire types the pages render, under the names the schema gives them. Components read
 *  these from the service they already import rather than reaching past it into the client. */
export type { Address, Order } from "@/lib/controllers/model";
