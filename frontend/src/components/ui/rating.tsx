"use client";

import * as React from "react";

import { cn } from "@/lib/cn";

import { StarIcon } from "./icon";

const MAX = 5;

/** A star rating that shows the fraction it was given.
 *
 *  A row of repeated glyphs cannot do this: a star is on or off, so 4.3 either rounds to 4 and
 *  loses the information, or renders as the text "4.3" and stops being a rating. Here a filled
 *  row is laid over an outlined one and clipped to `value / 5` of the width, so a partial star is
 *  genuinely partial and the difference between a 4.2 product and a 4.8 one is visible, which is
 *  the only reason to draw stars rather than print the number.
 *
 *  The previous implementation clipped a hand-authored path with an SVG `clipPath`. It now
 *  overlays two rows of the lucide glyph inside an `overflow-hidden` box, because the icon set is
 *  a component rather than a path constant. The box does the clipping, so nothing here needs a
 *  per-instance SVG id, which removes a whole class of bug: two ratings on one page used to be
 *  able to share an id, and the second was then clipped to the first one's value.
 */
export function Rating({
  value,
  className,
  ...props
}: { value: number; className?: string } & Omit<React.HTMLAttributes<HTMLSpanElement>, "role">) {
  const clamped = Math.min(MAX, Math.max(0, Number.isFinite(value) ? value : 0));
  // One decimal in the label. The shape is an approximation; the announced value should not be.
  const label = `${clamped.toFixed(1)} out of ${MAX}`;
  const stars = Array.from({ length: MAX }, (_, index) => index);

  return (
    <span
      role="img"
      aria-label={label}
      title={label}
      className={cn("relative inline-flex leading-none", className)}
      {...props}
    >
      <span aria-hidden="true" className="flex text-foreground/30">
        {stars.map((index) => (
          <StarIcon key={index} className="size-3.5" strokeWidth={1.5} />
        ))}
      </span>
      <span
        aria-hidden="true"
        className="absolute inset-y-0 left-0 flex overflow-hidden text-warning-text"
        style={{ width: `${(clamped / MAX) * 100}%` }}
      >
        {stars.map((index) => (
          <StarIcon
            key={index}
            className="size-3.5 shrink-0"
            strokeWidth={1.5}
            fill="currentColor"
          />
        ))}
      </span>
    </span>
  );
}
