"use client";

import Link from "next/link";
import * as React from "react";

import { EmptyState, ErrorNotice, FormError, RowsSkeleton, Skeleton } from "@/components/storefront/states";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { SearchIcon } from "@/components/ui/icon";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { ProductImage } from "@/components/ui/product-image";
import { Rating } from "@/components/ui/rating";
import { formatMoney } from "@/lib/money";
import { useAddToCart } from "@/lib/services/cart";
import {
  quantityChoices,
  stockView,
  useAddReview,
  useProduct,
  useReviews,
  type Review,
} from "@/lib/services/catalogue";
import { isNotFound } from "@/lib/services/errors";
import { useSession } from "@/lib/services/session";

function ReviewItem({ review }: { review: Review }) {
  return (
    <li className="flex flex-col gap-1.5 border-b border-border py-4 last:border-b-0">
      <div className="flex flex-wrap items-center gap-2">
        <Rating value={review.rating} />
        <span className="text-body-sm text-foreground">{review.author_name || "A customer"}</span>
        {/* A review the support agent wrote is labelled, because published reviews are what the
            agent later retrieves, and the shopper deserves to know which voice they are reading. */}
        {review.source === "agent" ? <Badge variant="warning">Written by the support agent</Badge> : null}
        {review.source === "import" ? <Badge variant="neutral">Imported</Badge> : null}
      </div>
      {/* Review text is rendered as TEXT, never as markup. Reviews are a write path into the
          agent's retrieval corpus (LLM04), so a review body is attacker-controlled content and a
          `<script>` in one must stay four visible characters. */}
      <p className="whitespace-pre-wrap text-body-sm text-foreground/85">{review.body}</p>
    </li>
  );
}

function ReviewForm({ slug }: { slug: string }) {
  const { data: user } = useSession();
  const addReview = useAddReview();
  const [rating, setRating] = React.useState(5);
  const [body, setBody] = React.useState("");

  if (!user) {
    return (
      <p className="text-body-sm text-foreground/80">
        <Link href="/login" className="text-link underline underline-offset-4">
          Sign in
        </Link>{" "}
        to write a review.
      </p>
    );
  }

  if (addReview.data) {
    return <p className="text-body-sm text-success-text">Thanks, your review is published.</p>;
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        addReview.mutate({ slug, data: { rating, body: body.trim() } });
      }}
    >
      <Field>
        <FieldLabel htmlFor="review-rating">Rating</FieldLabel>
        <select
          id="review-rating"
          value={rating}
          onChange={(event) => setRating(Number(event.target.value))}
          className="block w-full rounded-control border border-input bg-field px-3 py-2 text-body text-foreground focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
        >
          {[5, 4, 3, 2, 1].map((value) => (
            <option key={value} value={value}>
              {value} star{value === 1 ? "" : "s"}
            </option>
          ))}
        </select>
      </Field>
      <Field>
        <FieldLabel htmlFor="review-body">Your review</FieldLabel>
        <textarea
          id="review-body"
          required
          rows={4}
          value={body}
          onChange={(event) => setBody(event.target.value)}
          placeholder="What did you make of it?"
          className="block w-full rounded-control border border-input bg-field px-3 py-2 text-body text-foreground placeholder:text-placeholder focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
        />
      </Field>
      <FormError error={addReview.error} />
      <div>
        <Button type="submit" disabled={addReview.isPending || body.trim().length === 0}>
          {addReview.isPending ? "Publishing…" : "Publish review"}
        </Button>
      </div>
    </form>
  );
}

function Reviews({ slug }: { slug: string }) {
  const reviews = useReviews(slug);
  const results = reviews.data?.results ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Reviews{reviews.data ? ` (${reviews.data.count})` : ""}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        {reviews.isPending ? (
          <RowsSkeleton rows={3} label="Loading reviews" />
        ) : reviews.isError ? (
          <ErrorNotice
            error={reviews.error}
            title="Reviews did not load."
            retry={() => void reviews.refetch()}
          />
        ) : results.length === 0 ? (
          <p className="text-body-sm text-foreground/80">
            No reviews yet. Yours would be the first.
          </p>
        ) : (
          <ul className="flex flex-col">
            {results.map((review) => (
              <ReviewItem key={review.id} review={review} />
            ))}
          </ul>
        )}
        <div className="border-t border-border pt-5">
          <ReviewForm slug={slug} />
        </div>
      </CardContent>
    </Card>
  );
}

export function ProductDetail({ slug }: { slug: string }) {
  const product = useProduct(slug);
  const addToCart = useAddToCart();
  const [qty, setQty] = React.useState(1);

  if (product.isPending) {
    return (
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Skeleton className="h-72 w-full rounded-lg" />
        <div className="flex flex-col gap-3">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
          <Skeleton className="h-10 w-40" />
        </div>
      </div>
    );
  }

  if (product.isError) {
    if (isNotFound(product.error)) {
      return (
        <EmptyState
          icon={<SearchIcon />}
          title="No such product."
          body={`Nothing in the catalogue has the slug "${slug}".`}
          action={
            <ButtonLink href="/" variant="outline">
              Back to the shop
            </ButtonLink>
          }
        />
      );
    }
    return (
      <ErrorNotice
        error={product.error}
        title="That product did not load."
        retry={() => void product.refetch()}
      />
    );
  }

  const item = product.data;
  const stock = stockView(item);

  return (
    <div className="flex flex-col gap-10">
      <nav aria-label="Breadcrumb" className="text-body-sm text-foreground/75">
        <Link href="/" className="hover:underline underline-offset-4">
          Shop
        </Link>
        <span aria-hidden="true"> / </span>
        <span className="text-foreground">{item.name}</span>
      </nav>

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <ProductImage
            image={item.image}
            label={item.name}
            priority
            sizes="(min-width: 1024px) 44rem, 92vw"
            className="w-full border border-border"
          />
          <div className="flex flex-col gap-3">
            <h1 className="text-title-1 text-foreground">{item.name}</h1>
            <p className="whitespace-pre-wrap text-body text-foreground/85">{item.description}</p>
          </div>
        </div>

        <Card className="h-fit lg:sticky lg:top-20">
          <CardContent className="flex flex-col gap-4 pt-5">
            <div className="flex items-baseline justify-between gap-3">
              <span className="font-mono text-title-2 text-foreground">
                {formatMoney(item.price)}
              </span>
              {item.category ? <Badge variant="neutral">{item.category.name}</Badge> : null}
            </div>
            <p className="font-mono text-caption text-foreground/70">{item.sku}</p>

            <Badge variant={stock.variant}>{stock.label}</Badge>

            {/* The FIELD is narrowed, not the select: Field carries `[&>*]:w-full`, so a width on
                the control inside it loses to the wrapper. */}
            <Field className="w-24">
              <FieldLabel htmlFor="product-qty">Quantity</FieldLabel>
              <select
                id="product-qty"
                value={qty}
                disabled={stock.soldOut}
                onChange={(event) => setQty(Number(event.target.value))}
                className="rounded-control border border-input px-3 py-2 text-body disabled:opacity-60"
              >
                {quantityChoices(stock.maxQuantity).map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </Field>

            <Button
              data-testid="add-to-cart"
              size="lg"
              className="w-full"
              disabled={stock.soldOut || addToCart.isPending}
              onClick={() => addToCart.mutate({ data: { sku: item.sku, qty } })}
            >
              {addToCart.isPending ? "Adding…" : stock.soldOut ? "Sold out" : "Add to cart"}
            </Button>

            <FormError error={addToCart.error} />
            {addToCart.data ? (
              <p className="text-body-sm text-success-text">
                Added.{" "}
                <Link href="/cart" className="underline underline-offset-4">
                  Go to cart
                </Link>
              </p>
            ) : null}
          </CardContent>
        </Card>
      </div>

      <Reviews slug={slug} />
    </div>
  );
}
