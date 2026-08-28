/** Class joiner. Deliberately not `clsx` + `tailwind-merge`: the primitives build their class
 *  strings from closed variant maps, so there is never a conflicting pair to merge — the only job
 *  left is dropping falsey branches. */
export type ClassValue = string | false | null | undefined;

export function cn(...values: ClassValue[]): string {
  return values.filter(Boolean).join(" ");
}
