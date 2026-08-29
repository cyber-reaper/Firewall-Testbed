import { Slot } from "radix-ui";
import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/cn";

/** The status chip.
 *
 *  shadcn ships six look variants (default, secondary, destructive, outline, ghost, link). Those
 *  describe how a chip should look; almost every chip in this application is instead reporting
 *  *what something is*, and the token contract already names those states. So the variant set
 *  below is the contract's semantic families rather than a second set of adjectives:
 *
 *    neutral / default          structural, no claim
 *    success / warning / destructive   the ordinary semantic trio
 *    forward / sanitize / short-circuit / deny   the firewall rule-effect roles
 *
 *  The last four matter for the research surfaces. They are the same four roles the PolarStrike
 *  console paints a verdict with, so a screenshot of this testbed's agent trace and a screenshot
 *  of the console show one enforcement outcome in one colour.
 *
 *  Semantic chips are a TINT of the hue with the hue's `-text` role on top, never a solid fill.
 *  That is not decoration: `--success` at full strength measures 4.37:1 as 12px text, under the
 *  4.5 floor, which is exactly why the contract carries `--success-text` as a separate darker
 *  value. A solid-filled chip would have to fight that, and a row of five solid chips in a table
 *  reads as five buttons.
 */
const badgeVariants = cva(
  cn(
    "inline-flex w-fit shrink-0 items-center justify-center gap-1 overflow-hidden",
    "rounded-pill border border-transparent px-2 py-0.5",
    "text-tag-01 font-medium whitespace-nowrap transition-colors",
    "[&>svg]:pointer-events-none [&>svg]:size-3",
  ),
  {
    variants: {
      variant: {
        neutral: "bg-secondary text-secondary-foreground",
        primary: "bg-primary/12 text-primary-text",
        success: "bg-success/12 text-success-text",
        warning: "bg-warning/12 text-warning-text",
        destructive: "bg-destructive/10 text-destructive-text",
        outline: "border-border-strong text-foreground",
        solid: "bg-primary text-primary-foreground",
        forward: "bg-[var(--effect-forward)]/12 text-[var(--effect-forward-text)]",
        sanitize: "bg-[var(--effect-sanitize)]/12 text-[var(--effect-sanitize-text)]",
        "short-circuit":
          "bg-[var(--effect-short-circuit)]/12 text-[var(--effect-short-circuit-text)]",
        deny: "bg-[var(--effect-deny)]/10 text-[var(--effect-deny-text)]",
      },
    },
    defaultVariants: { variant: "neutral" },
  },
);

export type BadgeVariant = NonNullable<VariantProps<typeof badgeVariants>["variant"]>;

function Badge({
  className,
  variant = "neutral",
  asChild = false,
  ...props
}: React.ComponentProps<"span"> & VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "span";
  return (
    <Comp
      data-slot="badge"
      data-variant={variant}
      className={cn(badgeVariants({ variant }), className)}
      {...props}
    />
  );
}

export { Badge, badgeVariants };
