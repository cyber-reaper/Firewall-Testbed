import Image from "next/image";
import { ImageOff } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/cn";

/** A product photograph.
 *
 *  `Product.image` is a slug rather than a URL: the API names which picture a product has, and
 *  this module owns where the file lives and how it is served. A URL in the database would put a
 *  frontend routing decision in a Django column.
 *
 *  What was here before painted a hand-drawn SVG as a CSS mask over `currentColor`. It solved a
 *  real problem (an `<img>` renders an SVG in its own document, where `currentColor` resolves
 *  against that document, so the whole set would have stayed black in dark mode) but it was the
 *  wrong problem: at the size these appear, a small monochrome outline of a coffee cup beside a
 *  product name reads as an emoji whatever it was drawn with. A storefront that gets
 *  screenshotted into a paper needs photographs.
 *
 *  Twelve are vendored in `public/products/`, one per seeded product, each cropped to 4:3 so a
 *  catalogue row is one shape. Provenance and licence for every one is in
 *  `public/products/CREDITS.md`, which also records that two of the twelve are approximations.
 *
 *  `next/image` rather than a bare `<img>`: it emits the `srcset`, sets `loading="lazy"` below
 *  the fold, and reserves the box before the bytes arrive, which is what stops a twelve-tile grid
 *  reflowing as it loads.
 */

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
];

const AVAILABLE = new Set(KNOWN_IMAGES);

export function productImageUrl(image: string | null | undefined): string | null {
  return image && AVAILABLE.has(image) ? `/products/${image}.jpg` : null;
}

export interface ProductImageProps extends React.ComponentProps<"div"> {
  image: string | null | undefined;
  /** The product name. Pass it where the photograph is the only identification of the product;
   *  leave it off beside a product title, where naming it twice is noise and the image is
   *  decorative. */
  label?: string;
  /** Rendered width hint. The file is 1000px wide; this tells next/image which sizes to emit. */
  sizes?: string;
  priority?: boolean;
}

/** A product with no photograph. Deliberately visible rather than an empty box: the seeded
 *  catalogue is fully photographed, so anything reaching this frame is a data defect, and a blank
 *  tile would hide it. */
function NoPhotograph({ label }: { label?: string }) {
  return (
    <div
      role={label ? "img" : undefined}
      aria-label={label ? `${label} (no photograph)` : undefined}
      aria-hidden={label ? undefined : true}
      className="flex size-full items-center justify-center bg-secondary text-foreground/40"
    >
      <ImageOff className="size-8" strokeWidth={1.5} />
    </div>
  );
}

export function ProductImage({
  image,
  label,
  className,
  sizes = "(min-width: 1024px) 320px, (min-width: 640px) 45vw, 90vw",
  priority = false,
  ...props
}: ProductImageProps) {
  const url = productImageUrl(image);
  return (
    <div
      // 4:3 to match the files, so the box is the picture's shape and nothing is cropped twice.
      className={cn("relative aspect-[4/3] overflow-hidden rounded-lg bg-secondary", className)}
      {...props}
    >
      {url ? (
        <Image
          src={url}
          alt={label ?? ""}
          fill
          sizes={sizes}
          priority={priority}
          className="object-cover"
        />
      ) : (
        <NoPhotograph label={label} />
      )}
    </div>
  );
}
