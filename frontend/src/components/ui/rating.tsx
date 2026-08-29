"use client";

import * as React from "react";

import { cn } from "@/lib/cn";

import { STAR_PATH } from "./icon";

const MAX = 5;
const CELL = 24;

/** A star rating that shows the fraction it was given.
 *
 *  A row of repeated glyphs cannot do this: a text star is on or off, so 4.3 either rounds to 4
 *  and loses the information or renders as "4.3" and stops being a rating. Here the filled row is
 *  clipped to `value / 5` of the width, so a partial star is genuinely partial — the difference
 *  between a 4.2 product and a 4.8 one is visible, which is the only reason to draw stars at all.
 *
 *  The clip rectangle is per-instance (`useId`), because two ratings on one page would otherwise
 *  share an SVG id and the second would be clipped to the first one's value.
 */
export function Rating({
  value,
  className,
  ...props
}: { value: number; className?: string } & Omit<React.HTMLAttributes<HTMLSpanElement>, "role">) {
  const clipId = React.useId();
  const clamped = Math.min(MAX, Math.max(0, Number.isFinite(value) ? value : 0));
  // One decimal in the label: the shape is approximate, the announced value should not be.
  const label = `${clamped.toFixed(1)} out of ${MAX}`;
  const stars = Array.from({ length: MAX }, (_, index) => index * CELL);

  return (
    <span
      role="img"
      aria-label={label}
      title={label}
      className={cn("inline-flex text-body-sm leading-none", className)}
      {...props}
    >
      <svg
        viewBox={`0 0 ${MAX * CELL} ${CELL}`}
        height="1em"
        width={`${MAX}em`}
        aria-hidden="true"
        focusable="false"
      >
        <defs>
          <clipPath id={clipId}>
            <rect x="0" y="0" width={clamped * CELL} height={CELL} />
          </clipPath>
        </defs>
        <g
          className="text-foreground/35"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.4}
          strokeLinejoin="round"
        >
          {stars.map((x) => (
            <path key={x} d={STAR_PATH} transform={`translate(${x} 0)`} />
          ))}
        </g>
        <g className="text-warning-text" fill="currentColor" clipPath={`url(#${clipId})`}>
          {stars.map((x) => (
            <path key={x} d={STAR_PATH} transform={`translate(${x} 0)`} />
          ))}
        </g>
      </svg>
    </span>
  );
}
