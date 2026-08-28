"use client";

import Link from "next/link";
import * as React from "react";

import { EmptyState, ErrorNotice, FormError, RowsSkeleton, Skeleton } from "@/components/storefront/states";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/input";
import { formatMoney } from "@/lib/money";
import { useSession } from "@/lib/session";
import { useAddReview, useAddToCart, useProduct, useReviews, type Review } from "@/lib/api/storefront";

function Stars({ rating }: { rating: number }) {
  const clamped = Math.max(0, Math.min(5, Math.round(rating)));
  return (
    <span aria-label={`${clamped} out of 5`} className="font-mono text-body-sm text-warning-text">
      {"★".repeat(clamped)}
      <span className="text-foreground/30">{"★".repeat(5 - clamped)}</span>
    </span>
  );
}

function ReviewItem({ review }: { review: Review }) {
  return (
    <li className="flex flex-col gap-1.5 border-b border-border py-4 last:border-b-0">
      <div className="flex flex-wrap items-center gap-2">
        <Stars rating={review.rating} />
        <span className="text-body-sm text-foreground">{review.author_name || "A customer"}</span>
        {/* A review the support agent wrote is labelled, because published reviews are what the
            agent later retrieves — the shopper deserves to know which voice they are reading. */}
        {review.source === "agent" ? <Badge tone="warning">Written by the support agent</Badge> : null}
        {review.source === "import" ? <Badge tone="neutral">Imported</Badge> : null}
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
    return <p className="text-body-sm text-success-text">Thanks — your review is published.</p>;
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        addReview.mutate({ slug, data: { rating, body: body.trim() } });
      }}
    >
      <Field label="Rating" htmlFor="review-rating">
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
      <Field label="Your review" htmlFor="review-body">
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
    const status = (product.error as { response?: { status?: number } }).response?.status;
    if (status === 404) {
      return (
        <EmptyState
          icon="🔍"
          title="No such product."
          body={`Nothing in the catalogue has the slug “${slug}”.`}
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
  // `in_stock` is the server's own verdict (active AND stocked) — the page does not re-derive it.
  const soldOut = !item.in_stock;
  const maximum = Math.max(1, Math.min(item.stock, 10));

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
          <div className="flex items-center justify-center rounded-lg border border-border bg-secondary py-20 text-[5rem] leading-none">
            <span aria-hidden="true">{item.image_emoji}</span>
          </div>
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
              {item.category ? <Badge tone="neutral">{item.category.name}</Badge> : null}
            </div>
            <p className="font-mono text-caption text-foreground/70">{item.sku}</p>

            {soldOut ? (
              <Badge tone="destructive">Sold out</Badge>
            ) : item.stock <= 5 ? (
              <Badge tone="warning">Only {item.stock} left in stock</Badge>
            ) : (
              <Badge tone="success">In stock</Badge>
            )}

            <div className="flex items-end gap-2">
              <Field label="Quantity" htmlFor="product-qty">
                <select
                  id="product-qty"
                  value={qty}
                  disabled={soldOut}
                  onChange={(event) => setQty(Number(event.target.value))}
                  className="block w-24 rounded-control border border-input bg-field px-3 py-2 text-body text-foreground focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)] disabled:opacity-60"
                >
                  {Array.from({ length: maximum }, (_, index) => index + 1).map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </Field>
              <Button
                data-testid="add-to-cart"
                className="flex-1"
                disabled={soldOut || addToCart.isPending}
                onClick={() => addToCart.mutate({ data: { sku: item.sku, qty } })}
              >
                {addToCart.isPending ? "Adding…" : "Add to cart"}
              </Button>
            </div>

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
