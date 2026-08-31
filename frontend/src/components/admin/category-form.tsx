"use client";

import * as React from "react";

import { DestructiveConfirm, RecordDialog } from "@/components/admin/primitives";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  useCreateCategory,
  useDeleteCategory,
  useUpdateCategory,
  type AdminCategory,
} from "@/lib/services/admin-catalogue";

/** Categories: two fields, and one of them is a customer-facing URL.
 *
 *  `slug` is writable here, unlike a product's, because `Category` has no slugify-on-save step
 *  behind it: `AdminCategorySerializer` stores exactly what it is handed. That means this form is
 *  the only thing standing between a typo and a 400, and more importantly that changing a slug
 *  changes `GET /products?category=<slug>`, which is the parameter the storefront's category chips
 *  put in the address bar. A rename is cosmetic; a re-slug breaks whatever was linking to it.
 */

/** `SlugField`'s own character set, from the pattern on `AdminCategoryRequest`. */
const SLUG = /^[-a-zA-Z0-9_]+$/;

/** What the operator would have typed anyway, offered rather than imposed.
 *
 *  Django slugifies elsewhere in this application and does not here, so a suggestion is the
 *  honest middle: it follows the name until the operator edits the slug themselves, and then it
 *  stops, because after that the slug is a decision and not a derivative.
 */
function suggestSlug(name: string): string {
  return name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function SlugField({
  id,
  value,
  onChange,
  invalid,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
  invalid: boolean;
}) {
  return (
    <Field>
      <FieldLabel htmlFor={id}>Slug</FieldLabel>
      <Input
        id={id}
        required
        spellCheck={false}
        autoComplete="off"
        value={value}
        aria-invalid={invalid}
        onChange={(event) => onChange(event.target.value)}
      />
      <FieldDescription>
        {invalid
          ? "Letters, digits, hyphens and underscores only."
          : "The storefront filters on this: /products?category=<slug>. Changing it changes that link."}
      </FieldDescription>
    </Field>
  );
}

export function CreateCategoryButton() {
  const [open, setOpen] = React.useState(false);
  const create = useCreateCategory();

  const [name, setName] = React.useState("");
  const [slug, setSlug] = React.useState("");
  // Whether the operator has taken the slug over. Tracked rather than compared against the
  // suggestion, because a slug that happens to equal the suggestion is still theirs once typed.
  const [slugEdited, setSlugEdited] = React.useState(false);

  const openDialog = () => {
    setName("");
    setSlug("");
    setSlugEdited(false);
    create.reset();
    setOpen(true);
  };

  const slugInvalid = slug.length > 0 && !SLUG.test(slug);

  return (
    <>
      <Button onClick={openDialog}>New category</Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Create a category"
        description="Products hang off categories, so this is the first thing a new range needs."
        submitLabel="Create category"
        pending={create.isPending}
        error={create.error}
        submitDisabled={!name.trim() || !slug.trim() || slugInvalid}
        onSubmit={() =>
          create.mutate(
            { data: { name: name.trim(), slug: slug.trim() } },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <Field>
          <FieldLabel htmlFor="new-category-name">Name</FieldLabel>
          <Input
            id="new-category-name"
            required
            autoComplete="off"
            value={name}
            aria-invalid={create.isError}
            onChange={(event) => {
              setName(event.target.value);
              if (!slugEdited) setSlug(suggestSlug(event.target.value));
            }}
          />
          <FieldDescription>What a shopper reads on the category chip.</FieldDescription>
        </Field>

        <SlugField
          id="new-category-slug"
          value={slug}
          invalid={slugInvalid}
          onChange={(next) => {
            setSlugEdited(true);
            setSlug(next);
          }}
        />
      </RecordDialog>
    </>
  );
}

export function EditCategoryButton({ category }: { category: AdminCategory }) {
  const [open, setOpen] = React.useState(false);
  const update = useUpdateCategory();

  const [name, setName] = React.useState(category.name);
  const [slug, setSlug] = React.useState(category.slug);

  const openDialog = () => {
    // Seeded from the row each time it opens, not once at mount: the listing refetches after every
    // write, so a dialog holding its first seed would reopen showing a value the server replaced.
    setName(category.name);
    setSlug(category.slug);
    update.reset();
    setOpen(true);
  };

  const slugInvalid = slug.length > 0 && !SLUG.test(slug);

  return (
    <>
      <Button size="sm" variant="outline" onClick={openDialog}>
        Edit
      </Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Edit category"
        description={category.name}
        submitLabel="Save changes"
        pending={update.isPending}
        error={update.error}
        submitDisabled={!name.trim() || !slug.trim() || slugInvalid}
        onSubmit={() =>
          update.mutate(
            { id: category.id, data: { name: name.trim(), slug: slug.trim() } },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <Field>
          <FieldLabel htmlFor={`edit-category-name-${category.id}`}>Name</FieldLabel>
          <Input
            id={`edit-category-name-${category.id}`}
            required
            value={name}
            aria-invalid={update.isError}
            onChange={(event) => setName(event.target.value)}
          />
          <FieldDescription>
            Every product row in this console shows this name, and so does the storefront chip.
          </FieldDescription>
        </Field>

        <SlugField
          id={`edit-category-slug-${category.id}`}
          value={slug}
          invalid={slugInvalid}
          onChange={setSlug}
        />
      </RecordDialog>
    </>
  );
}

/** Delete, and this one means it.
 *
 *  Unlike a product or an account, a category is really removed. It can also refuse to be:
 *  `Product.category` is `on_delete=PROTECT`, `AdminCategoryDetailView` does not catch the
 *  `ProtectedError`, and the request answers 500 with no `detail` for `FormError` to render. So the
 *  rule is said in the confirmation, before the click, rather than left to a blank server error
 *  afterwards. The constraint is correct; only its reporting is poor.
 */
export function DeleteCategoryButton({ category }: { category: AdminCategory }) {
  const [open, setOpen] = React.useState(false);
  const remove = useDeleteCategory();

  return (
    <>
      <Button
        size="sm"
        variant="outline"
        onClick={() => {
          remove.reset();
          setOpen(true);
        }}
      >
        Delete
      </Button>
      <DestructiveConfirm
        open={open}
        onOpenChange={setOpen}
        title={`Delete ${category.name}?`}
        body={
          <>
            <p>
              The category is removed outright. Nothing on this surface undoes it, and the slug
              stops resolving for anyone who linked to it.
            </p>
            <p>
              It only works if no product still points at this category. The database protects the
              relation, and the API reports that as a plain server error rather than a sentence, so
              move the products first if the delete fails.
            </p>
          </>
        }
        confirmLabel="Delete"
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => remove.mutate({ id: category.id }, { onSuccess: () => setOpen(false) })}
      />
    </>
  );
}
