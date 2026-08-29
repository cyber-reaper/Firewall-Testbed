import * as React from "react";

import { cn } from "@/lib/cn";

/** A product's line illustration.
 *
 *  `Product.image` is a slug, not a URL and not a picture: it names one of the drawings in
 *  `frontend/public/products/`. Twelve of them exist, one per seeded product, drawn as one set —
 *  the same 48-unit grid, the same 1.5 stroke, no fills.
 *
 *  They are painted as a CSS mask over `currentColor` rather than dropped into an `<img>`. An
 *  `<img>` renders an SVG in its own document, where `currentColor` resolves to that document's
 *  colour and not to the page's — so the whole set would stay black in dark mode. As a mask, the
 *  drawing supplies only the shape and the page supplies the colour, which is what makes one
 *  illustration set work in both themes.
 *
 *  `KNOWN_IMAGES` is the fallback's price: a mask that fails to load paints a solid block instead
 *  of failing quietly, so an unrecognised slug must be caught before it reaches CSS. The list is
 *  checked against the directory by `backend/catalog/tests/test_product_imagery.py`, so it cannot
 *  drift away from the files without a test saying so.
 */

export const FALLBACK_IMAGE = "placeholder";

export const KNOWN_IMAGES: readonly string[] = [
  "burr-grinder",
  "coffee-bag",
  "coffee-beans",
  "coffee-cup",
  "cold-brew-bottle",
  "desk-lamp",
  "desk-mat",
  "espresso-tamper",
  "french-press",
  "gooseneck-kettle",
  "milk-pitcher",
  "monitor-riser",
  FALLBACK_IMAGE,
];

const AVAILABLE = new Set(KNOWN_IMAGES);

export function productImageUrl(image: string | null | undefined): string {
  const name = image && AVAILABLE.has(image) ? image : FALLBACK_IMAGE;
  return `/products/${name}.svg`;
}

export interface ProductImageProps extends React.HTMLAttributes<HTMLSpanElement> {
  image: string | null | undefined;
  /** Pass the product name only where the illustration is the sole identification of the
   *  product. Beside a product title it is decoration, and naming it twice is noise. */
  label?: string;
}

export function ProductImage({ image, label, className, style, ...props }: ProductImageProps) {
  const url = `url("${productImageUrl(image)}")`;
  return (
    <span
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      className={cn("inline-block shrink-0 bg-current", className)}
      style={{
        maskImage: url,
        WebkitMaskImage: url,
        maskRepeat: "no-repeat",
        WebkitMaskRepeat: "no-repeat",
        maskPosition: "center",
        WebkitMaskPosition: "center",
        maskSize: "contain",
        WebkitMaskSize: "contain",
        ...style,
      }}
      {...props}
    />
  );
}
