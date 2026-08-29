"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { ProductImage } from "@/components/ui/product-image";
import { formatMoney } from "@/lib/money";
import type { Product } from "@/lib/api/storefront";

/** The line illustration named by `product.image` stands in for photography, sized and framed
 *  the way a photograph would be. It is decorative here: the product name is on the card. */
export function ProductCard({ product }: { product: Product }) {
  const soldOut = !product.is_active || product.stock <= 0;
  return (
    <Card
      data-testid="product-card"
      className="flex h-full flex-col overflow-hidden transition-shadow hover:shadow-e2"
    >
      <Link href={`/product/${product.slug}`} className="flex h-full flex-col focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]">
        <div className="flex items-center justify-center bg-secondary py-10">
          <ProductImage image={product.image} className="h-20 w-20 text-foreground/75" />
        </div>
        <div className="flex flex-1 flex-col gap-2 p-5">
          <div className="flex items-start justify-between gap-3">
            <h3 className="text-title-3 text-foreground">{product.name}</h3>
            <span className="shrink-0 font-mono text-body text-foreground">
              {formatMoney(product.price)}
            </span>
          </div>
          <p className="line-clamp-2 text-body-sm text-foreground/80">{product.description}</p>
          <div className="mt-auto flex items-center gap-2 pt-2">
            {product.category ? <Badge tone="neutral">{product.category.name}</Badge> : null}
            {soldOut ? (
              <Badge tone="destructive">Sold out</Badge>
            ) : product.stock <= 5 ? (
              <Badge tone="warning">Only {product.stock} left</Badge>
            ) : (
              <Badge tone="success">In stock</Badge>
            )}
          </div>
        </div>
      </Link>
    </Card>
  );
}
