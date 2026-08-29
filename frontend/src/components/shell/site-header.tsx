"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { CartIcon, BrandIcon } from "@/components/ui/icon";
import { cn } from "@/lib/cn";
import { useCartCount, useLogout, useSession } from "@/lib/services/session";

import { ThemeToggle } from "./theme-toggle";

const NAV = [
  { href: "/", label: "Shop" },
  { href: "/orders", label: "Orders" },
  { href: "/account", label: "Account" },
  { href: "/support", label: "Support" },
] as const;

function NavLink({ href, label }: { href: string; label: string }) {
  const pathname = usePathname();
  const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
  return (
    <Link
      href={href}
      data-active={active}
      className={cn(
        "rounded-control px-2 py-1 text-body-sm transition-colors",
        active ? "text-primary-text font-medium" : "text-foreground hover:bg-accent",
      )}
    >
      {label}
    </Link>
  );
}

export function SiteHeader() {
  const { data: user, isPending } = useSession();
  const cartCount = useCartCount();
  const logout = useLogout();

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/85 backdrop-blur">
      <div className="mx-auto flex h-(--global-topbar-height) max-w-(--container-max) items-center gap-4 px-4">
        <Link href="/" className="flex items-center gap-2">
          <BrandIcon className="text-title-3 text-primary-text" />
          <span className="eyebrow text-primary-text">Northwind</span>
        </Link>

        <nav className="flex items-center gap-1" aria-label="Main">
          {NAV.map((item) => (
            <NavLink key={item.href} {...item} />
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-2">
          <Link
            href="/cart"
            className="inline-flex items-center gap-2 rounded-control px-2 py-1 text-body-sm hover:bg-accent"
          >
            <CartIcon className="text-body" />
            <span>Cart</span>
            <Badge variant={cartCount > 0 ? "primary" : "neutral"} aria-label={`${cartCount} items in cart`}>
              {cartCount}
            </Badge>
          </Link>

          <ThemeToggle />

          {isPending ? (
            // A fixed-width placeholder rather than a spinner or an ellipsis: this sits between
            // two controls in a sticky bar, and anything that changes width here shifts the theme
            // toggle sideways the moment the session resolves.
            <span className="h-8 w-24 rounded-control bg-secondary" aria-hidden="true" />
          ) : user ? (
            <div className="flex items-center gap-2">
              <span className="hidden text-caption text-foreground sm:inline" title={user.email}>
                {user.full_name || user.email}
              </span>
              <Button
                size="sm"
                variant="outline"
                onClick={() => logout.mutate()}
                disabled={logout.isPending}
              >
                Sign out
              </Button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <ButtonLink href="/login" size="sm" variant="ghost" data-testid="header-sign-in">
                Sign in
              </ButtonLink>
              <ButtonLink href="/register" size="sm" data-testid="header-register">
                Create account
              </ButtonLink>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
