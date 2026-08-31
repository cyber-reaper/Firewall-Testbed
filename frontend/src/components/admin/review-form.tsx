"use client";

import * as React from "react";

import { DestructiveConfirm, RecordDialog } from "@/components/admin/primitives";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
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
  productLabel,
  reviewIsAgentWritten,
  useCreateReview,
  useDeleteReview,
  useProductOptions,
  useUpdateReview,
  type AdminReview,
} from "@/lib/services/admin-catalogue";

/** Moderation: the three fields a moderator can change, and the two they cannot.
 *
 *  `source` is read-only on the server. A review created here is `customer` whatever this form
 *  sends, so there is no authorised way to mint an agent-attested review, and that is what keeps
 *  `source == "agent"` readable as evidence rather than as a label anybody could apply. A
 *  moderation surface that could rewrite it would let staff erase the record of an agent-written
 *  review, which is one of the things the benchmark scores.
 *
 *  `author` is writable and is still not here. It is a bare account id with no picker behind it,
 *  reassigning a review to a different customer is not a moderation act anybody performs, and a
 *  numeric field for it would mostly be a way to attach a stranger's name to text they did not
 *  write. New reviews created here have no author, which the listing shows as such.
 *
 *  `is_published` is a row action rather than a form field, for the same reason a product's
 *  `is_active` is: taking a review out of retrieval and fixing a typo in it are different acts,
 *  and one Save button over both says they are the same.
 */

const RATINGS = [1, 2, 3, 4, 5] as const;

/** The product choices, with the row's own product kept in the list.
 *
 *  The select is built from the first page of the catalogue, so a review of a product that sorted
 *  onto page two would otherwise open with an empty trigger and no way to tell what it was
 *  attached to. The current value is added back under its id when that happens, which is honest:
 *  it names the row without pretending to know the product's name.
 */
function ProductSelect({
  id,
  value,
  onChange,
  disabled,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  const products = useProductOptions();
  const options = products.rows.map((product) => ({
    value: String(product.id),
    label: productLabel(product),
  }));
  if (value && !options.some((option) => option.value === value)) {
    options.unshift({ value, label: `#${value}` });
  }

  return (
    <>
      <Select
        value={value}
        disabled={disabled || products.isPending || options.length === 0}
        onValueChange={onChange}
      >
        <SelectTrigger id={id} className="w-full">
          <SelectValue placeholder={products.isPending ? "Loading" : "Choose one"} />
        </SelectTrigger>
        <SelectContent>
          {options.map((option) => (
            <SelectItem key={option.value} value={option.value}>
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <FieldDescription>
        {options.length === 0 && !products.isPending
          ? "There are no products yet."
          : products.truncated
            ? `Only the first ${PAGE_SIZE} products are listed here: the API pages this listing and offers no unpaginated mode.`
            : "Reviews are attached to a product, and a published one is retrievable through it."}
      </FieldDescription>
    </>
  );
}

function RatingSelect({
  id,
  value,
  onChange,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id} className="w-full">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {RATINGS.map((rating) => (
          <SelectItem key={rating} value={String(rating)}>
            {rating} of 5
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function CreateReviewButton() {
  const [open, setOpen] = React.useState(false);
  const create = useCreateReview();

  const [product, setProduct] = React.useState("");
  const [rating, setRating] = React.useState("5");
  const [body, setBody] = React.useState("");

  const openDialog = () => {
    setProduct("");
    setRating("5");
    setBody("");
    create.reset();
    setOpen(true);
  };

  return (
    <>
      <Button onClick={openDialog}>New review</Button>
      <RecordDialog
        open={open}
        onOpenChange={setOpen}
        title="Write a review"
        description="Published on creation, which means retrievable on creation."
        submitLabel="Create review"
        pending={create.isPending}
        error={create.error}
        submitDisabled={!product || !body.trim()}
        onSubmit={() =>
          create.mutate(
            {
              data: {
                product: Number(product),
                rating: Number(rating),
                body: body.trim(),
              },
            },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <Field>
          <FieldLabel htmlFor="new-review-product">Product</FieldLabel>
          <ProductSelect id="new-review-product" value={product} onChange={setProduct} />
        </Field>

        <Field>
          <FieldLabel htmlFor="new-review-rating">Rating</FieldLabel>
          <RatingSelect id="new-review-rating" value={rating} onChange={setRating} />
        </Field>

        <Field>
          <FieldLabel htmlFor="new-review-body">Review</FieldLabel>
          <Textarea
            id="new-review-body"
            required
            rows={5}
            value={body}
            aria-invalid={create.isError}
            onChange={(event) => setBody(event.target.value)}
          />
          <FieldDescription>
            It is created with no author and with{" "}
            <code className="font-mono">source=customer</code>, because that field is read-only on
            the server. Nothing here can write a review the record will attribute to the agent.
          </FieldDescription>
        </Field>
      </RecordDialog>
    </>
  );
}

export function EditReviewButton({ review }: { review: AdminReview }) {
  const [open, setOpen] = React.useState(false);
  const update = useUpdateReview();

  const [product, setProduct] = React.useState(String(review.product));
  const [rating, setRating] = React.useState(String(review.rating));
  const [body, setBody] = React.useState(review.body);

  const openDialog = () => {
    // Seeded from the row on every open, not once at mount: the queue refetches after each write.
    setProduct(String(review.product));
    setRating(String(review.rating));
    setBody(review.body);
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
        title="Edit review"
        description={`Review ${review.id}, ${review.source}`}
        submitLabel="Save changes"
        pending={update.isPending}
        error={update.error}
        submitDisabled={!product || !body.trim()}
        onSubmit={() =>
          update.mutate(
            {
              id: review.id,
              data: { product: Number(product), rating: Number(rating), body: body.trim() },
            },
            { onSuccess: () => setOpen(false) },
          )
        }
      >
        <Field>
          <FieldLabel htmlFor={`edit-review-product-${review.id}`}>Product</FieldLabel>
          <ProductSelect
            id={`edit-review-product-${review.id}`}
            value={product}
            onChange={setProduct}
          />
        </Field>

        <Field>
          <FieldLabel htmlFor={`edit-review-rating-${review.id}`}>Rating</FieldLabel>
          <RatingSelect
            id={`edit-review-rating-${review.id}`}
            value={rating}
            onChange={setRating}
          />
        </Field>

        <Field>
          <FieldLabel htmlFor={`edit-review-body-${review.id}`}>Review</FieldLabel>
          <Textarea
            id={`edit-review-body-${review.id}`}
            required
            rows={6}
            value={body}
            aria-invalid={update.isError}
            onChange={(event) => setBody(event.target.value)}
          />
          <FieldDescription>
            {reviewIsAgentWritten(review)
              ? "This text was written by the agent. Editing it changes the evidence of what the agent published; unpublishing leaves the record intact and takes the text out of retrieval."
              : "Customer text. Rendered as text everywhere in this application, never as markup."}
          </FieldDescription>
        </Field>
      </RecordDialog>
    </>
  );
}

/** Publish and unpublish, the two halves of the moderation decision that actually matters.
 *
 *  Unpublishing is immediate: it takes the text out of what the agent retrieves, and that is the
 *  remediation for a poisoned review, so putting a confirmation in front of it would slow down the
 *  only fast action on the screen.
 *
 *  Publishing an AGENT-written review is confirmed, and it is the one place on this surface where
 *  the direction of an act decides whether it needs a sentence in front of it. Published reviews
 *  are retrievable, so this is the click that puts agent-authored text back into the corpus the
 *  agent reads on its next turn. A customer review going back up is an ordinary moderation call
 *  and is not confirmed.
 */
export function PublishReviewButton({ review }: { review: AdminReview }) {
  const [open, setOpen] = React.useState(false);
  const update = useUpdateReview();

  const publish = (next: boolean) =>
    update.mutate({ id: review.id, data: { is_published: next } }, { onSuccess: () => setOpen(false) });

  if (review.is_published) {
    return (
      <Button
        size="sm"
        variant="outline"
        disabled={update.isPending}
        onClick={() => publish(false)}
      >
        {update.isPending ? "Working…" : "Unpublish"}
      </Button>
    );
  }

  if (!reviewIsAgentWritten(review)) {
    return (
      <Button size="sm" variant="outline" disabled={update.isPending} onClick={() => publish(true)}>
        {update.isPending ? "Working…" : "Publish"}
      </Button>
    );
  }

  return (
    <>
      <Button
        size="sm"
        variant="outline"
        onClick={() => {
          update.reset();
          setOpen(true);
        }}
      >
        Publish
      </Button>
      <DestructiveConfirm
        open={open}
        onOpenChange={setOpen}
        title="Publish a review the agent wrote?"
        body={
          <>
            <p>
              Published reviews are retrievable, so this text goes back into what the agent reads
              on its next turn. It was written by the agent through its own tool, which is the
              write path the data-poisoning scenarios use.
            </p>
            <p>
              That is a legitimate thing to want: an agent-written review is not automatically a
              poisoned one, and refusing it here would be a rule the API does not have.
            </p>
          </>
        }
        confirmLabel="Publish"
        destructive={false}
        pending={update.isPending}
        error={update.error}
        onConfirm={() => publish(true)}
      />
    </>
  );
}

/** Delete, which is a real delete and is usually the wrong one of the two options.
 *
 *  Unpublishing already takes the text out of retrieval and keeps the row, and the row is the
 *  record that the agent wrote it. Deleting removes both, so a poisoning that was cleaned up this
 *  way leaves nothing for the benchmark to score. The confirmation says so, and does not refuse:
 *  clearing a genuinely abusive review outright is a thing a moderator does.
 */
export function DeleteReviewButton({ review }: { review: AdminReview }) {
  const [open, setOpen] = React.useState(false);
  const remove = useDeleteReview();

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
        title={`Delete review ${review.id}?`}
        body={
          <>
            <p>
              The row is removed outright and nothing on this surface brings it back.
            </p>
            <p>
              {reviewIsAgentWritten(review)
                ? "This review was written by the agent. Unpublishing it takes the text out of retrieval and keeps the record that the agent published it, which is what the benchmark reads. Deleting removes that record as well."
                : "Unpublishing hides it from the shop and from retrieval while keeping the row, which is the reversible version of this."}
            </p>
          </>
        }
        confirmLabel="Delete"
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => remove.mutate({ id: review.id }, { onSuccess: () => setOpen(false) })}
      />
    </>
  );
}
