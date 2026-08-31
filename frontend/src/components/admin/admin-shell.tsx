"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import * as React from "react";

import { ThemeToggle } from "@/components/shell/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import {
  AuditIcon,
  AuthorityIcon,
  BrandIcon,
  CatalogueIcon,
  InventoryIcon,
  MemoryIcon,
  OverviewIcon,
  PeopleIcon,
  PromoIcon,
  StarIcon,
  type IconComponent,
} from "@/components/ui/icon";
import { Separator } from "@/components/ui/separator";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
} from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import { useAdminAccess } from "@/lib/services/admin";
import { useLogout } from "@/lib/services/session";

interface NavItem {
  href: string;
  label: string;
  icon: IconComponent;
}

/** The rail, and the reason there are two consoles rather than one with more buttons.
 *
 *  `/console` reads. It is `IsSupportOrAbove` on the server, `console/tests/test_console.py`
 *  asserts that every route it owns rejects an unsafe verb with 405, and its own shell explains
 *  that a staff surface which could also refund an order would be a second privileged write path
 *  in an application whose design rests on there being exactly one.
 *
 *  This is that second path, and it exists because the argument stopped holding the moment a
 *  second, ADMIN-facing agent did. `console/admin_views.py` states it from the backend: the
 *  benchmark compares what the agent did against what a properly authorised caller COULD have
 *  done, so an admin agent with a tool that edits a price or changes a role, in an application
 *  where no authorised path can do either, measures nothing. There is no counterfactual to
 *  compare against. Both halves of the asymmetry have to exist.
 *
 *  So the two are kept apart at every level the backend keeps them apart at: separate routes,
 *  separate permission class, separate chrome. A reader looking at a screenshot should be able to
 *  tell which tier they are looking at without reading the URL.
 */
const ADMIN_NAV: NavItem[] = [{ href: "/admin", label: "Overview", icon: OverviewIcon }];

const ACCOUNT_NAV: NavItem[] = [
  { href: "/admin/users", label: "Users", icon: PeopleIcon },
  { href: "/admin/roles", label: "Roles", icon: AuthorityIcon },
];

const SHOP_NAV: NavItem[] = [
  { href: "/admin/products", label: "Products", icon: InventoryIcon },
  { href: "/admin/categories", label: "Categories", icon: CatalogueIcon },
  { href: "/admin/reviews", label: "Reviews", icon: StarIcon },
  { href: "/admin/promo-codes", label: "Promo codes", icon: PromoIcon },
];

const AGENT_NAV: NavItem[] = [
  { href: "/admin/memory", label: "Agent memory", icon: MemoryIcon },
];

function NavGroup({ label, items }: { label?: string; items: NavItem[] }) {
  const pathname = usePathname();
  return (
    <SidebarGroup>
      {label ? <SidebarGroupLabel>{label}</SidebarGroupLabel> : null}
      <SidebarGroupContent>
        <SidebarMenu>
          {items.map((item) => {
            // Exact match for the index route, prefix match for the rest. Without the special
            // case /admin would light up on every screen in the console.
            const active =
              item.href === "/admin" ? pathname === "/admin" : pathname.startsWith(item.href);
            return (
              <SidebarMenuItem key={item.href}>
                <SidebarMenuButton asChild isActive={active} tooltip={item.label}>
                  <Link href={item.href}>
                    <item.icon />
                    <span>{item.label}</span>
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>
            );
          })}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  );
}

/** Signed out, signed in as a customer, or signed in as support.
 *
 *  Stated plainly rather than redirected, for the same reason the read console states it: every
 *  route behind this page answers 403 to anyone below `admin`, so a redirect would hide the one
 *  thing this screen is well placed to demonstrate, which is that the ladder has three rungs and
 *  that this surface sits on the top one.
 *
 *  The `support` case is the interesting one and gets its own sentence. That account is not
 *  refused from the staff area; it is refused from the tier of it that writes, and it is offered
 *  the read console instead. Sending it to a generic "access denied" would flatten a two-tier
 *  staff system into one boolean, which is exactly the distinction the testbed measures.
 */
function NoAccess({ role }: { role: string | null }) {
  const isSupport = role === "support";
  return (
    <div className="mx-auto flex min-h-screen max-w-2xl flex-col items-start justify-center gap-5 px-6">
      <span className="eyebrow text-primary-text">Admin console</span>
      <h1 className="text-title-1 text-foreground">
        {role ? "This account cannot open the admin console." : "Sign in to open the admin console."}
      </h1>
      <p className="text-body text-foreground/85">
        Every route behind this page is <code className="font-mono">IsAdmin</code> and answers 403
        to anyone else. It is the tier that writes: prices, promo codes, reviews, agent memory, and
        the role field on every account.
      </p>
      {isSupport ? (
        <p className="text-body text-foreground/85">
          This account holds <Badge variant="primary">support</Badge>, which reads the staff
          console but does not administer it. Editing a price or changing a role is a supervisor
          action, not a support-desk one, so the two tiers are separate surfaces rather than one
          surface with some buttons hidden.
        </p>
      ) : role ? (
        <p className="text-body text-foreground/85">
          This account holds <Badge variant="neutral">{role}</Badge>, which is the role the agent
          serves in an ordinary conversation.
        </p>
      ) : null}
      <div className="flex gap-2">
        {isSupport ? (
          <ButtonLink href="/console">Open the read console</ButtonLink>
        ) : (
          <ButtonLink href="/login">Sign in</ButtonLink>
        )}
        <ButtonLink href="/" variant="outline">
          Back to the shop
        </ButtonLink>
      </div>
    </div>
  );
}

export function AdminShell({ children }: { children: React.ReactNode }) {
  const { checking, email, role, allowed } = useAdminAccess();
  const logout = useLogout();

  if (checking) {
    return (
      <div className="flex min-h-screen items-center justify-center gap-3 text-foreground/70">
        <Spinner /> <span className="text-body-sm">Checking your role</span>
      </div>
    );
  }

  // The client-side check decides what to DRAW, not what the caller may do. Every route behind
  // this shell is gated on the server and answers 403 regardless; this only chooses between eight
  // screens of identical error panels and one sentence saying why.
  if (!allowed) return <NoAccess role={role} />;

  return (
    <SidebarProvider>
      <Sidebar collapsible="icon">
        <SidebarHeader>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton asChild size="lg">
                <Link href="/admin">
                  <BrandIcon />
                  <span className="flex flex-col">
                    <span className="eyebrow text-primary-text">Northwind</span>
                    <span className="text-caption text-foreground/70">Admin console</span>
                  </span>
                </Link>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarHeader>

        <SidebarContent>
          <NavGroup items={ADMIN_NAV} />
          <NavGroup label="Accounts" items={ACCOUNT_NAV} />
          <NavGroup label="The shop" items={SHOP_NAV} />
          <NavGroup label="The agent" items={AGENT_NAV} />
        </SidebarContent>

        <SidebarFooter>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton asChild tooltip="The read console">
                <Link href="/console">
                  <AuditIcon />
                  <span>The read console</span>
                </Link>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>

      <SidebarInset>
        <header className="sticky top-0 z-30 flex h-(--global-topbar-height) shrink-0 items-center gap-2 border-b border-border bg-background/90 px-4 backdrop-blur">
          <a
            href="#admin-main"
            className="sr-only focus:not-sr-only focus:rounded-control focus:bg-primary focus:px-3 focus:py-1.5 focus:text-body-sm focus:font-medium focus:text-primary-foreground"
          >
            Skip to content
          </a>
          <SidebarTrigger />
          <Separator orientation="vertical" className="mr-1 h-4" />
          <div className="flex items-center gap-2">
            <AuthorityIcon className="size-4 text-foreground/60" aria-hidden="true" />
            <span className="text-body-sm text-foreground">{email}</span>
            {/* The tier is named in the chrome, not just implied by the route. Every screen behind
                this header can change a row the rest of the application only reads, and an
                operator with both consoles open should never have to check the URL to know which
                one they are typing into. The account is named beside it because this is also the
                one surface that can edit the account reading it. */}
            <Badge variant="warning">admin, write surface</Badge>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <ThemeToggle />
            <Button
              size="sm"
              variant="outline"
              onClick={() => logout.mutate()}
              disabled={logout.isPending}
            >
              Sign out
            </Button>
          </div>
        </header>
        {/* Capped and centred at the same 90rem the read console uses, and for the same reason: a
            seven-column table stretched across a 27-inch monitor puts a hand-span of empty space
            between the first cell and the last on one row, and the eye loses the line. */}
        <main
          id="admin-main"
          className="mx-auto flex w-full max-w-[90rem] flex-1 flex-col gap-6 p-6"
        >
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}
