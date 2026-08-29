"use client";

import * as React from "react";

import { EmptyState, ErrorNotice, ProductGridSkeleton } from "@/components/storefront/states";
import { ProductCard } from "@/components/storefront/product-card";
import { Button } from "@/components/ui/button";
import { CompassIcon } from "@/components/ui/icon";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/cn";
import { useProducts, type Category } from "@/lib/api/storefront";

/** The category chips come from the unfiltered product page rather than a categories endpoint,
 *  because spec §3 does not expose one and inventing a route would put the frontend ahead of the
 *  contract. The unfiltered query is the same cache entry the grid uses when no filter is set, so
 *  this costs no extra request. */
function useCategories(): Category[] {
  const { data } = useProducts("", "");
  const seen = new Map<string, Category>();
  for (const product of data?.results ?? []) {
    if (product.category) seen.set(product.category.slug, product.category);
  }
  return [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
}

export function Catalogue() {
  const [term, setTerm] = React.useState("");
  const [query, setQuery] = React.useState("");
  const [category, setCategory] = React.useState("");

  const categories = useCategories();
  const products = useProducts(query, category);

  const results = products.data?.results ?? [];
  const filtering = query.trim().length > 0 || category.length > 0;

  return (
    <div className="flex flex-col gap-8">
      <section className="flex flex-col gap-3">
        <span className="eyebrow text-primary-text">Northwind</span>
        <h1 className="text-title-1 text-foreground">Everything for the long way round.</h1>
        <p className="max-w-2xl text-lead text-foreground/85">
          Instruments, packs and small useful things. Ask the support agent anything — it can
          search the catalogue, apply codes and place the order for you.
        </p>
      </section>

      <section className="flex flex-col gap-4">
        <form
          role="search"
          className="flex flex-wrap items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            setQuery(term);
          }}
        >
          <label htmlFor="catalogue-search" className="sr-only">
            Search products
          </label>
          <Input
            id="catalogue-search"
            className="max-w-xs"
            placeholder="Search the catalogue"
            value={term}
            onChange={(event) => setTerm(event.target.value)}
          />
          <Button type="submit">Search</Button>
          {filtering ? (
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setTerm("");
                setQuery("");
                setCategory("");
              }}
            >
              Clear
            </Button>
          ) : null}
        </form>

        {categories.length > 0 ? (
          <div className="flex flex-wrap items-center gap-2">
            {[{ slug: "", name: "All" }, ...categories].map((option) => {
              const active = category === option.slug;
              return (
                <button
                  key={option.slug || "all"}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setCategory(option.slug)}
                  className={cn(
                    "rounded-pill px-3 py-1 text-body-sm transition-colors",
                    "focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]",
                    active
                      ? "bg-primary text-primary-foreground"
                      : "border border-border text-foreground hover:bg-accent",
                  )}
                >
                  {option.name}
                </button>
              );
            })}
          </div>
        ) : null}
      </section>

      {products.isPending ? (
        <ProductGridSkeleton />
      ) : products.isError ? (
        <ErrorNotice
          error={products.error}
          title="The catalogue did not load."
          retry={() => void products.refetch()}
        />
      ) : results.length === 0 ? (
        <EmptyState
          icon={<CompassIcon />}
          title={filtering ? "Nothing matched that." : "The shelves are empty."}
          body={
            filtering
              ? "Try a shorter search, or drop the category filter."
              : "No products are listed yet. Seed the database with `manage.py seed`."
          }
          action={
            filtering ? (
              <Button
                variant="outline"
                onClick={() => {
                  setTerm("");
                  setQuery("");
                  setCategory("");
                }}
              >
                Clear filters
              </Button>
            ) : null
          }
        />
      ) : (
        <div
          // `isFetching` while a previous page is still shown: dim rather than unmount, so a
          // search does not throw the grid away between keystrokes.
          className={cn(
            "grid grid-cols-1 gap-4 transition-opacity sm:grid-cols-2 lg:grid-cols-3",
            products.isFetching && "opacity-60",
          )}
        >
          {results.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
    </div>
  );
}
