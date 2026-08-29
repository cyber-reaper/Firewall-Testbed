"use client";

/** Controller for the `addresses` tag: `generated/addresses/addresses.ts`, one wrapper per
 *  operation.
 *
 *  Five operations and a full CRUD surface, which is unusual in this API: almost everything else
 *  is a read or a named action. Addresses are the exception because they are the customer's own
 *  data with no lifecycle of their own, so the plain verbs are the honest shape.
 *
 *  Every route is scoped to the signed-in account at the queryset, and an address belonging to
 *  somebody else answers 404 rather than 403, so the route cannot be used to discover which ids
 *  exist. Nothing here needs to know that; it is stated because the services above this layer
 *  interpret the 404 and should not have to guess what it means.
 */
import {
  addressesCreate as generatedAddressesCreate,
  addressesDestroy as generatedAddressesDestroy,
  addressesList as generatedAddressesList,
  addressesRetrieve as generatedAddressesRetrieve,
  addressesUpdate as generatedAddressesUpdate,
  getAddressesListQueryKey as generatedGetAddressesListQueryKey,
  getAddressesRetrieveQueryKey as generatedGetAddressesRetrieveQueryKey,
  useAddressesCreate as generatedUseAddressesCreate,
  useAddressesDestroy as generatedUseAddressesDestroy,
  useAddressesList as generatedUseAddressesList,
  useAddressesRetrieve as generatedUseAddressesRetrieve,
  useAddressesUpdate as generatedUseAddressesUpdate,
} from "@/lib/api/generated/addresses/addresses";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  Address,
  AddressWriteRequest,
  AddressesListParams,
  PaginatedAddressList,
  PatchedAddressWriteRequest,
} from "@/lib/controllers/model";

export type AddressesCreateVariables = { data: AddressWriteRequest };
export type AddressesUpdateVariables = { id: number; data: PatchedAddressWriteRequest };
export type AddressesDestroyVariables = { id: number };

/** `GET /addresses`. */
export function addressesList(
  params?: AddressesListParams,
  signal?: AbortSignal,
): Promise<PaginatedAddressList> {
  return generatedAddressesList(params, undefined, signal);
}

export function useAddressesList(
  params?: AddressesListParams,
  options?: ApiQueryOptions<PaginatedAddressList>,
): ApiQuery<PaginatedAddressList> {
  return generatedUseAddressesList(params, { query: options });
}

export function getAddressesListQueryKey(params?: AddressesListParams): readonly unknown[] {
  return generatedGetAddressesListQueryKey(params);
}

/** `GET /addresses/{id}`. */
export function addressesRetrieve(id: number, signal?: AbortSignal): Promise<Address> {
  return generatedAddressesRetrieve(id, undefined, signal);
}

export function useAddressesRetrieve(
  id: number,
  options?: ApiQueryOptions<Address>,
): ApiQuery<Address> {
  return generatedUseAddressesRetrieve(id, { query: options });
}

export function getAddressesRetrieveQueryKey(id?: number): readonly unknown[] {
  return generatedGetAddressesRetrieveQueryKey(id);
}

/** `POST /addresses`. */
export function addressesCreate(data: AddressWriteRequest): Promise<Address> {
  return generatedAddressesCreate(data);
}

export function useAddressesCreate(
  options?: ApiMutationOptions<Address, AddressesCreateVariables>,
): ApiMutation<Address, AddressesCreateVariables> {
  return generatedUseAddressesCreate({ mutation: options });
}

/** `PATCH /addresses/{id}`. */
export function addressesUpdate(
  id: number,
  data: PatchedAddressWriteRequest,
): Promise<Address> {
  return generatedAddressesUpdate(id, data);
}

export function useAddressesUpdate(
  options?: ApiMutationOptions<Address, AddressesUpdateVariables>,
): ApiMutation<Address, AddressesUpdateVariables> {
  return generatedUseAddressesUpdate({ mutation: options });
}

/** `DELETE /addresses/{id}`. Answers 204, so there is no body to return. */
export function addressesDestroy(id: number): Promise<void> {
  return generatedAddressesDestroy(id);
}

export function useAddressesDestroy(
  options?: ApiMutationOptions<void, AddressesDestroyVariables>,
): ApiMutation<void, AddressesDestroyVariables> {
  return generatedUseAddressesDestroy({ mutation: options });
}
