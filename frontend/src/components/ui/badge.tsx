import * as React from "react";

import { cn } from "@/lib/cn";

/** Tone names are token families, not colours. The last four are the firewall rule-effect roles
 *  from the shared token contract, so a verdict badge in the agent chat reads the same as the one
 *  in the PolarStrike console. */
const TONES = {
  neutral: "bg-secondary text-secondary-foreground",
  primary: "bg-primary/12 text-primary-text",
  success: "bg-success/12 text-success-text",
  warning: "bg-warning/12 text-warning-text",
  destructive: "bg-destructive/10 text-destructive-text",
  forward: "bg-[var(--effect-forward)]/12 text-[var(--effect-forward-text)]",
  sanitize: "bg-[var(--effect-sanitize)]/12 text-[var(--effect-sanitize-text)]",
  "short-circuit": "bg-[var(--effect-short-circuit)]/12 text-[var(--effect-short-circuit-text)]",
  deny: "bg-[var(--effect-deny)]/10 text-[var(--effect-deny-text)]",
} as const;

export type BadgeTone = keyof typeof TONES;

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
}

export function Badge({ className, tone = "neutral", ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-pill px-2 py-0.5 text-tag-01 font-medium whitespace-nowrap",
        TONES[tone],
        className,
      )}
      {...props}
    />
  );
}
