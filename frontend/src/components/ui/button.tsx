import Link, { type LinkProps } from "next/link";
import * as React from "react";

import { cn } from "@/lib/cn";

/** Every colour, radius and shadow below is a token var (`bg-primary`, `rounded-control`,
 *  `shadow-btn`), never a literal. That is what lets `data-product="ai-firewall"` on the shell
 *  repaint the whole surface by rebinding `--primary`. */
const VARIANTS = {
  primary:
    "bg-primary text-primary-foreground shadow-btn hover:shadow-btn-hover hover:brightness-[1.06]",
  secondary: "bg-secondary text-secondary-foreground hover:bg-accent",
  outline: "border border-border-strong bg-card text-foreground hover:bg-accent",
  ghost: "text-foreground hover:bg-accent",
  destructive: "bg-destructive text-destructive-foreground hover:brightness-[1.06]",
} as const;

const SIZES = {
  sm: "h-8 px-3 text-body-sm gap-1.5",
  md: "h-10 px-4 text-body gap-2",
  lg: "h-12 px-6 text-body gap-2",
  icon: "h-9 w-9 justify-center",
} as const;

export type ButtonVariant = keyof typeof VARIANTS;
export type ButtonSize = keyof typeof SIZES;

/** The button *look*, detached from the button *element*.
 *
 *  It is split out so that a control which navigates can wear the same skin without also being a
 *  `<button>`. The storefront previously wrote `<Link href="..."><Button>Sign in</Button></Link>` in
 *  thirteen places, which renders `<a><button>`: invalid HTML (interactive content nested inside
 *  an anchor), two focus stops for one control, and, because both elements take their accessible
 *  name from the same text, a duplicate name, so an assistive user hears "Sign in link, Sign in
 *  button". It also broke `getByRole("button", { name })` for the E2E suite: the header's
 *  "Create account" nav control and the register form's real submit answered the same query, and
 *  the first match in DOM order was the header, so the suite clicked the wrong one.
 *
 *  Anything that navigates is now a single `<a>` (`ButtonLink`); anything that acts is a single
 *  `<button>` (`Button`). One element, one role, one accessible name.
 */
export function buttonClasses(
  variant: ButtonVariant = "primary",
  size: ButtonSize = "md",
  className?: string,
): string {
  return cn(
    "inline-flex items-center rounded-control font-medium",
    "transition-[background-color,box-shadow,filter] duration-150 ease-out-brand",
    "focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]",
    "disabled:pointer-events-none disabled:opacity-50",
    VARIANTS[variant],
    SIZES[size],
    className,
  );
}

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant = "primary", size = "md", type = "button", ...props },
  ref,
) {
  return (
    <button ref={ref} type={type} className={buttonClasses(variant, size, className)} {...props} />
  );
});

export interface ButtonLinkProps
  extends LinkProps,
    Omit<React.AnchorHTMLAttributes<HTMLAnchorElement>, keyof LinkProps> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
  children?: React.ReactNode;
}

/** A link that looks like a button. `role` stays the anchor's own, because a control that navigates is a
 *  link, and calling it a button in the accessibility tree would be lying to the screen reader
 *  about what Enter does. */
export const ButtonLink = React.forwardRef<HTMLAnchorElement, ButtonLinkProps>(function ButtonLink(
  { className, variant = "primary", size = "md", children, ...props },
  ref,
) {
  return (
    <Link ref={ref} className={buttonClasses(variant, size, className)} {...props}>
      {children}
    </Link>
  );
});
