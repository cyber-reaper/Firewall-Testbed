import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/** The shadcn class joiner, required by every generated primitive.
 *
 *  The previous implementation was a plain `filter(Boolean).join(" ")` on the argument that the
 *  primitives here built their classes from closed variant maps, so no conflicting pair could
 *  occur. That argument does not survive shadcn: its components exist to be adjusted by a
 *  `className` at the call site, and `cn("px-4", "px-2")` must resolve to `px-2` rather than
 *  emitting both and letting stylesheet order decide.
 *
 *  `clsx` handles conditional forms (arrays, objects, nested); `twMerge` resolves Tailwind
 *  conflicts last-wins. Both are what the generated components are written against, so this is
 *  not a preference.
 */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export type { ClassValue };
