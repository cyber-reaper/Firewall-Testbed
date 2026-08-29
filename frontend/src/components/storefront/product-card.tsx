"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { ProductImage } from "@/components/ui/product-image";
import { formatMoney } from "@/lib/money";
import { stockView, type Product } from "@/lib/services/catalogue";

/** A catalogue tile.
 *
 *  The photograph spans the card at its own 4:3 shape rather than sitting as a thumbnail on a
 *  tinted panel. That band was what the previous line drawings needed, because centring a 20px
 *  outline in a 200px panel is the only way to make a drawing that small look deliberate. A
 *  photograph does not need it and reads as a product without it.
 *
 *  ONE LINK, wrapping the whole tile. Splitting the picture and the title into two links doubles
 *  the tab stops on this page from twelve to twenty-four and gives the same destination two
 *  entries in a screen reader's link list.
 *
 *  The picture is decorative, so its alt text is empty. The product name is the next element
 *  inside the same link, and naming both makes every tile announce itself twice.
 *
 *  The hover treatment moves the SHADOW and the border, not the geometry. A tile that lifts or
 *  scales on hover nudges its neighbours in a grid whose rows are already aligned, and the whole
 *  row shivers as the pointer crosses it.
 *
 *  There is no average rating on the tile. `Product` does not carry one, and the reviews it would
 *  be computed from are a separate paginated endpoint, so a tile that showed a score would be
 *  twelve extra requests on the first paint of the catalogue for one number each.
 */
export function ProductCard({
  product,
  priority = false,
}: {
  product: Product;
  priority?: boolean;
}) {
  const stock = stockView(product);

  return (
    <Card
      data-testid="product-card"
      data-sold-out={stock.soldOut}
      className="group/tile gap-0 overflow-hidden py-0 transition-[box-shadow,border-color] duration-150 hover:border-border-strong hover:shadow-e2 motion-reduce:transition-none"
    >
      <Link href={`/product/${product.slug}`} className="flex h-full flex-col">
        <div className="relative">
          <ProductImage
            image={product.image}
            priority={priority}
            className="w-full rounded-none border-b border-border"
            sizes="(min-width: 1024px) 22rem, (min-width: 640px) 45vw, 92vw"
          />
          {/* Sold out is the one state that changes what the tile is FOR, so it is said on the
              picture rather than left to a chip at the bottom that a scanning eye skips. */}
          {stock.soldOut ? (
            <span className="absolute top-3 left-3">
              <Badge variant="destructive">Sold out</Badge>
            </span>
          ) : null}
        </div>

        <div className="flex flex-1 flex-col gap-2 p-5">
          <div className="flex items-start justify-between gap-3">
            <h3 className="text-title-3 text-foreground group-hover/tile:text-primary-text">
              {product.name}
            </h3>
            <span className="shrink-0 font-mono text-body tabular-nums text-foreground">
              {formatMoney(product.price)}
            </span>
          </div>

          <p className="line-clamp-2 text-body-sm text-foreground/80">{product.description}</p>

          <div className="mt-auto flex flex-wrap items-center gap-2 pt-3">
            {product.category ? <Badge variant="neutral">{product.category.name}</Badge> : null}
            {/* Sold out already reads on the picture; repeating it here would be the third time
                the same fact appears on one tile. */}
            {stock.soldOut ? null : <Badge variant={stock.variant}>{stock.label}</Badge>}
          </div>
        </div>
      </Link>
    </Card>
  );
}
