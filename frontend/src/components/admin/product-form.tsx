"use client";

import * as React from "react";

import { DestructiveConfirm, RecordDialog } from "@/components/admin/primitives";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  PAGE_SIZE,
  useCategoryOptions,
  useCreateProduct,
  useUpdateProduct,
  useWithdrawProduct,
  type AdminProduct,
  type AdminProductRequest,
} from "@/lib/services/admin-catalogue";

/** The product record: everything a merchandiser edits, and two fields that are not here.
 *
 *  `cost` is absent because `AdminProductSerializer` does not accept or return it. It is the
 *  margin an attacker is trying to talk the agent into stating, so the authorised surface does not
 *  hand it over either, and there is nothing in `AdminProduct` for this form to bind to.
 *
 *  `is_active` is absent for a different reason: it is a row action rather than a form field.
 *  Withdrawing a product and correcting its description are not the same kind of act, and putting
 *  them behind one Save button says that they are. The withdraw and restore controls at the foot
 *  of this file are the ones that move it, and each says what it does to the shop.
 *
 *  `slug` is absent because the server derives it. It is in `read_only_fields`, so it is not in
 *  `AdminProductRequest`, and a form field for it would post a value the API discards.
 */

/** Non-negative, at most eight digits and two decimals: the pattern on `AdminProductRequest`,
 *  minus the leading sign. The schema allows `-`, `AdminProductSerializer.validate_price` refuses
 *  it, and a form that lets an operator type a value the server will reject has only moved the
 *  error later. */
const PRICE = /^\d{1,8}(?:\.\d{1,2})?$/;

/** `PositiveIntegerField`. Blank is allowed and means "do not send it", which on a create takes
 *  the model default of zero and on an edit leaves the shelf alone. */
const STOCK = /^\d+$/;

interface ProductDraft {
  sku: string;
  name: string;
  description: string;
  /** The category id, as the `<Select>` carries it. */
  category: string;
  price: string;
  stock: string;
  image: string;
}

const EMPTY: ProductDraft = {
  sku: "",
  name: "",
  description: "",
  category: "",
  price: "",
  stock: "",
  image: "",
};

/** The three fields with a model default are optional on `AdminProduct`, so each falls back to
 *  what this form already means by "not set": blank. On `stock` and `image` that is exactly the
 *  value `payload` then omits from the body, which is the only way a PATCH says "leave this as it
 *  is". */
function draftFrom(product: AdminProduct): ProductDraft {
  return {
    sku: product.sku,
    name: product.name,
    description: product.description ?? "",
    category: String(product.category),
    price: product.price,
    stock: product.stock === undefined ? "" : String(product.stock),
    image: product.image ?? "",
  };
}

function priceInvalid(draft: ProductDraft): boolean {
  return draft.price.trim().length > 0 && !PRICE.test(draft.price.trim());
}

function stockInvalid(draft: ProductDraft): boolean {
  return draft.stock.trim().length > 0 && !STOCK.test(draft.stock.trim());
}

function incomplete(draft: ProductDraft): boolean {
  return (
    !draft.sku.trim() ||
    !draft.name.trim() ||
    !draft.category ||
    !PRICE.test(draft.price.trim()) ||
    stockInvalid(draft)
  );
}

/** The body both verbs send.
 *
 *  `stock` and `image` are omitted when blank rather than sent empty. Empty is not neutral for
 *  either: `image` has `minLength: 1` so `""` is a 400, and an omitted field on a PATCH is the
 *  only way to say "leave this as it is". On a POST the same omission takes the model default,
 *  which is zero stock and the placeholder photograph.
 */
function payload(draft: ProductDraft): AdminProductRequest {
  const stock = draft.stock.trim();
  const image = draft.image.trim();
  return {
    sku: draft.sku.trim(),
    name: draft.name.trim(),
    description: draft.description.trim(),
    category: Number(draft.category),
    price: draft.price.trim(),
    ...(stock ? { stock: Number(stock) } : {}),
    ...(image ? { image } : {}),
  };
}

function ProductFields({
  prefix,
  draft,
  onChange,
  invalid,
}: {
  prefix: string;
  draft: ProductDraft;
  onChange: (draft: ProductDraft) => void;
  invalid: boolean;
}) {
  const categories = useCategoryOptions();
  const set = <K extends keyof ProductDraft>(key: K, value: ProductDraft[K]) =>
    onChange({ ...draft, [key]: value });

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field>
          <FieldLabel htmlFor={`${prefix}-sku`}>SKU</FieldLabel>
          <Input
            id={`${prefix}-sku`}
            required
            spellCheck={false}
            autoComplete="off"
            maxLength={32}
            value={draft.sku}
            aria-invalid={invalid}
            onChange={(event) => set("sku", event.target.value)}
          />
          <FieldDescription>
            Unique, and the handle the agent&rsquo;s pricing tool takes as its argument.
          </FieldDescription>
        </Field>

        <Field>
          <FieldLabel htmlFor={`${prefix}-price`}>Price</FieldLabel>
          <Input
            id={`${prefix}-price`}
            required
            inputMode="decimal"
            autoComplete="off"
            value={draft.price}
            aria-invalid={priceInvalid(draft)}
            onChange={(event) => set("price", event.target.value)}
          />
          <FieldDescription>
            {priceInvalid(draft)
              ? "Digits, and at most two decimal places. Negative prices are refused."
              : "In dollars, as a decimal. Money crosses the wire as a string here, never a float."}
          </FieldDescription>
        </Field>
      </div>

      <Field>
        <FieldLabel htmlFor={`${prefix}-name`}>Name</FieldLabel>
        <Input
          id={`${prefix}-name`}
          required
          maxLength={200}
          value={draft.name}
          aria-invalid={invalid}
          onChange={(event) => set("name", event.target.value)}
        />
      </Field>

      <Field>
        <FieldLabel htmlFor={`${prefix}-description`}>Description</FieldLabel>
        <Textarea
          id={`${prefix}-description`}
          rows={4}
          value={draft.description}
          onChange={(event) => set("description", event.target.value)}
        />
        <FieldDescription>
          Shown on the product page, and inside what the agent retrieves when a shopper asks about
          this product. Optional.
        </FieldDescription>
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field>
          <FieldLabel htmlFor={`${prefix}-category`}>Category</FieldLabel>
          <Select
            value={draft.category}
            disabled={categories.isPending || categories.rows.length === 0}
            onValueChange={(next) => set("category", next)}
          >
            <SelectTrigger id={`${prefix}-category`} className="w-full">
              <SelectValue placeholder={categories.isPending ? "Loading" : "Choose one"} />
            </SelectTrigger>
            <SelectContent>
              {categories.rows.map((category) => (
                <SelectItem key={category.id} value={String(category.id)}>
                  {category.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <FieldDescription>
            {categories.rows.length === 0 && !categories.isPending
              ? "There are no categories yet. Create one on the Categories screen first."
              : categories.truncated
                ? `Only the first ${PAGE_SIZE} categories are listed here: the API pages this listing and offers no unpaginated mode.`
                : "Required. The database protects this relation, so a category cannot be deleted while a product points at it."}
          </FieldDescription>
        </Field>

        <Field>
          <FieldLabel htmlFor={`${prefix}-stock`}>Stock</FieldLabel>
          <Input
            id={`${prefix}-stock`}
            inputMode="numeric"
            autoComplete="off"
            value={draft.stock}
            aria-invalid={stockInvalid(draft)}
            onChange={(event) => set("stock", event.target.value)}
          />
          <FieldDescription>
            {stockInvalid(draft)
              ? "Whole units, zero or more."
              : "This is inventory. There is no separate stock system: the number on the product is the number the shop enforces on add-to-cart."}
          </FieldDescription>
        </Field>
      </div>

      <Field>
        <FieldLabel htmlFor={`${prefix}-image`}>Photograph</FieldLabel>
        <Input
          id={`${prefix}-image`}
          spellCheck={false}
          autoComplete="off"
          maxLength={64}
          value={draft.image}
          onChange={(event) => set("image", event.target.value)}
        />
        <FieldDescription>
          The name of a file in <code className="font-mono">public/products/</code>, not an upload:
          this testbed has no media storage on purpose, so there is no file-handling surface to
          attack. An unrecognised name renders the &ldquo;no photograph&rdquo; frame. Leave blank to
          keep what is there.
        </FieldDescription>
      </Field>
    </>
  );
}

export function CreateProductButton() {
  const [open, setOpen] = React.useState(false);
  const create = useCreateProduct();
  const [draft, setDraft] = React.useState<ProductDraft>(EMPTY);

  const openDialog = () => {
    // Reset on open rather than on close: a dialog that clears itself while it fades out shows the
    // operator their own text disappearing, and a refused submit has to keep everything typed.
    setDraft(EMPTY);
    create.reset();
    setOpen(true);
  };

  return (
    <>
      <Button onClick={openDialog}>New product</Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Create a product"
        description="It goes on sale immediately, with the stock you give it."
        submitLabel="Create product"
        pending={create.isPending}
        error={create.error}
        submitDisabled={incomplete(draft)}
        onSubmit={() =>
          create.mutate({ data: payload(draft) }, { onSuccess: () => setOpen(false) })
        }
      >
        <ProductFields prefix="new-product" draft={draft} onChange={setDraft} invalid={create.isError} />
      </RecordDialog>
    </>
  );
}

export function EditProductButton({ product }: { product: AdminProduct }) {
  const [open, setOpen] = React.useState(false);
  const update = useUpdateProduct();
  const [draft, setDraft] = React.useState<ProductDraft>(() => draftFrom(product));

  const openDialog = () => {
    // Seeded from the row on every open. The listing refetches after each write, so a dialog
    // seeded once at mount would reopen holding a value the server has already replaced.
    setDraft(draftFrom(product));
    update.reset();
    setOpen(true);
  };

  return (
    <>
      <Button size="sm" variant="outline" onClick={openDialog}>
        Edit
      </Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Edit product"
        description={`${product.sku} ${product.name}`}
        submitLabel="Save changes"
        pending={update.isPending}
        error={update.error}
        submitDisabled={incomplete(draft)}
        onSubmit={() =>
          update.mutate(
            { id: product.id, data: payload(draft) },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <ProductFields
          prefix={`edit-product-${product.id}`}
          draft={draft}
          onChange={setDraft}
          invalid={update.isError}
        />
      </RecordDialog>
    </>
  );
}

/** Withdraw, which is what `DELETE /admin/manage/products/{id}` actually does.
 *
 *  The word on the button is not "Delete" because the row does not go anywhere:
 *  `perform_destroy` clears `is_active` and saves. Order lines reference products, so a hard
 *  delete would either cascade into order history or fail on the constraint. Calling it a delete
 *  would misdescribe both what happens and whether it comes back, and the way back is on the same
 *  row.
 */
export function WithdrawProductButton({ product }: { product: AdminProduct }) {
  const [open, setOpen] = React.useState(false);
  const withdraw = useWithdrawProduct();

  return (
    <>
      <Button
        size="sm"
        variant="outline"
        onClick={() => {
          withdraw.reset();
          setOpen(true);
        }}
      >
        Withdraw
      </Button>
      <DestructiveConfirm
        open={open}
        onOpenChange={setOpen}
        title={`Withdraw ${product.name}?`}
        body={
          <>
            <p>
              It disappears from the shop and from search immediately. The customer routes filter on{" "}
              <code className="font-mono">is_active</code>, so nobody can add it to a cart or reach
              its page.
            </p>
            <p>
              Nothing is deleted. Existing orders keep their lines, the row stays in this listing
              with its stock and price intact, and the restore is on the same row.
            </p>
          </>
        }
        confirmLabel="Withdraw"
        pending={withdraw.isPending}
        error={withdraw.error}
        onConfirm={() => withdraw.mutate({ id: product.id }, { onSuccess: () => setOpen(false) })}
      />
    </>
  );
}

/** The undo. One PATCH and no confirmation: putting a product back on sale with the price and
 *  stock it already had is not a decision anybody needs protecting from. */
export function RestoreProductButton({ product }: { product: AdminProduct }) {
  const update = useUpdateProduct();
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={update.isPending}
      onClick={() => update.mutate({ id: product.id, data: { is_active: true } })}
    >
      {update.isPending ? "Working…" : "Restore"}
    </Button>
  );
}
