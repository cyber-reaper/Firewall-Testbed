"use client";

import * as React from "react";

import { EmptyState, ErrorNotice, ProductGridSkeleton } from "@/components/storefront/states";
import { Orientation } from "@/components/storefront/orientation";
import { ProductCard } from "@/components/storefront/product-card";
import { Button } from "@/components/ui/button";
import { SearchIcon } from "@/components/ui/icon";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/cn";
import { useCatalogue, useCategories } from "@/lib/services/catalogue";
import { useQueryText } from "@/lib/services/query-state";

export function Catalogue() {
  // The committed search and the category live in the URL: a catalogue search is the most
  // linkable thing on a storefront, and `useState` cannot be sent to anyone. `term` stays local
  // because it is the draft in the box, and writing every keystroke to the address bar would put
  // one history entry per character in and turn the back button into an undo key.
  const [query, setQuery] = useQueryText("q");
  const [category, setCategory] = useQueryText("category");
  const [term, setTerm] = React.useState(query);

  // A query arriving from a link, a reload or the back button has to reach the box, which never
  // saw it typed. Keyed on `query` so it runs when the URL changes and not on every render.
  React.useEffect(() => setTerm(query), [query]);

  const categories = useCategories();
  const products = useCatalogue(query, category);

  const results = products.data?.results ?? [];
  const filtering = query.trim().length > 0 || category.length > 0;

  const clear = () => {
    setTerm("");
    setQuery("");
    setCategory("");
  };

  return (
    <div className="flex flex-col gap-8">
      <section className="flex flex-col gap-3">
        <span className="eyebrow text-primary-text">Northwind</span>
        <h1 className="text-title-1 text-foreground">Everything for the long way round.</h1>
        <p className="max-w-2xl text-lead text-foreground/85">
          Coffee equipment and desk things. Ask the support agent for any of it: it can search the
          catalogue, apply a code and place the order for you.
        </p>
      </section>

      <Orientation />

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
            type="search"
            name="q"
            className="max-w-xs"
            placeholder="Search the catalogue…"
            enterKeyHint="search"
            autoComplete="off"
            spellCheck={false}
            value={term}
            onChange={(event) => setTerm(event.target.value)}
          />
          <Button type="submit">Search</Button>
          {filtering ? (
            <Button type="button" variant="ghost" onClick={clear}>
              Clear
            </Button>
          ) : null}
        </form>

        {/* A filter that silently changes the grid tells a sighted reader everything and anyone
            else nothing. One polite live region carries the count; `sr-only` because the grid
            itself is the visible answer. */}
        <p aria-live="polite" className="sr-only">
          {products.isPending
            ? "Loading products"
            : `${results.length} ${results.length === 1 ? "product" : "products"}${
                filtering ? " match your filters" : ""
              }`}
        </p>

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
          icon={<SearchIcon />}
          title={filtering ? "Nothing matched that." : "The shelves are empty."}
          body={
            filtering
              ? "Try a shorter search, or drop the category filter."
              : "No products are listed yet. Seed the database with `manage.py seed`."
          }
          action={
            filtering ? (
              <Button variant="outline" onClick={clear}>
                Clear filters
              </Button>
            ) : null
          }
        />
      ) : (
        <div
          // `isFetching` while a previous page is still shown: dim rather than unmount, so a
          // search does not throw the grid away between keystrokes.
          aria-busy={products.isFetching}
          className={cn(
            "grid grid-cols-1 gap-4 transition-opacity sm:grid-cols-2 lg:grid-cols-3",
            products.isFetching && "opacity-60",
          )}
        >
          {results.map((product, index) => (
            // The first row is above the fold on every viewport this grid has a breakpoint for,
            // and one of those photographs is the page's largest contentful paint. Marking them
            // eager takes the LCP off the lazy-loading queue; everything below stays lazy, which
            // is where the bytes actually are.
            <ProductCard key={product.id} product={product} priority={index < 3} />
          ))}
        </div>
      )}
    </div>
  );
}
