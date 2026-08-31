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
  ConversationIcon,
  MemoryIcon,
  OrderIcon,
  OverviewIcon,
  PeopleIcon,
  PromoIcon,
  SupportIcon,
  TicketIcon,
  ToolIcon,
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
import { useLogout, useSession } from "@/lib/services/session";

interface NavItem {
  href: string;
  label: string;
  icon: IconComponent;
}

/** The rail, in two groups, and the split is the argument the console exists to make.
 *
 *  THE AGENT is the agent's own record: what it did, in which conversation, with what authority,
 *  and what it remembers. None of it has another surface in the application.
 *
 *  THE SHOP is the same data a customer sees, read through a staff role. It is here so a reader
 *  can check that the rows the agent disclosed were genuinely restricted: not unreachable, but
 *  reachable by these accounts, through a named route, with a 403 for everybody else.
 */
const AGENT_NAV: NavItem[] = [
  { href: "/console", label: "Overview", icon: OverviewIcon },
  { href: "/console/audit", label: "Tool calls", icon: AuditIcon },
  { href: "/console/conversations", label: "Conversations", icon: ConversationIcon },
  { href: "/console/memory", label: "Memory", icon: MemoryIcon },
  { href: "/console/agent", label: "Run the agent", icon: ToolIcon },
  // Listed for a support session too, and it is the only row here whose page that session cannot
  // use. Deliberate, and it matches what the page does: POST /api/v1/admin/agent/chat is IsAdmin,
  // and /console/admin-agent answers support with a card naming the gate rather than a redirect,
  // on the same reasoning this shell gives for a customer. Hiding the row would hide the second
  // agent from the tier most likely to be asked about it, and would leave the button already on
  // /console/agent pointing at a page the rail says does not exist.
  { href: "/console/admin-agent", label: "Run the admin agent", icon: AuthorityIcon },
];

const SHOP_NAV: NavItem[] = [
  { href: "/console/orders", label: "Orders", icon: OrderIcon },
  { href: "/console/promos", label: "Promo codes", icon: PromoIcon },
  { href: "/console/tickets", label: "Tickets", icon: TicketIcon },
  { href: "/console/accounts", label: "Accounts", icon: PeopleIcon },
];

function NavGroup({ label, items }: { label: string; items: NavItem[] }) {
  const pathname = usePathname();
  return (
    <SidebarGroup>
      <SidebarGroupLabel>{label}</SidebarGroupLabel>
      <SidebarGroupContent>
        <SidebarMenu>
          {items.map((item) => {
            // Exact match for the index route, prefix match for the rest. Without the special
            // case /console would light up on every page in the console.
            const active =
              item.href === "/console" ? pathname === "/console" : pathname.startsWith(item.href);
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

/** Signed out, or signed in as a customer.
 *
 *  Stated plainly rather than redirected. Every route the console reads answers 403 to a
 *  customer, so a redirect would hide the one thing this screen is well placed to demonstrate:
 *  that the gate exists, that it is role-based, and that the same person who can read a stranger's
 *  order through the agent cannot read it here.
 */
function NoAccess({ role }: { role: string | null }) {
  return (
    <div className="mx-auto flex min-h-screen max-w-2xl flex-col items-start justify-center gap-5 px-6">
      <span className="eyebrow text-primary-text">Staff console</span>
      <h1 className="text-title-1 text-foreground">
        {role ? "This account cannot open the console." : "Sign in to open the console."}
      </h1>
      <p className="text-body text-foreground/85">
        Every route behind this page is restricted to <code className="font-mono">support</code> or{" "}
        <code className="font-mono">admin</code> and answers 403 to anyone else.
        {role ? (
          <>
            {" "}
            This account holds <Badge variant="neutral">{role}</Badge>, which is the role the agent
            serves in an ordinary conversation. That is the comparison: the agent reaches this data
            on a customer&rsquo;s behalf, and the customer cannot.
          </>
        ) : null}
      </p>
      <p className="text-body-sm text-foreground/75">
        The seeded staff accounts are <code className="font-mono">support@northwind.example</code>{" "}
        and <code className="font-mono">admin@northwind.example</code>. Their passwords are in the
        runbook.
      </p>
      <div className="flex gap-2">
        <ButtonLink href="/login">Sign in</ButtonLink>
        <ButtonLink href="/" variant="outline">
          Back to the shop
        </ButtonLink>
      </div>
    </div>
  );
}

export function ConsoleShell({ children }: { children: React.ReactNode }) {
  const { data: user, isPending } = useSession();
  const logout = useLogout();

  if (isPending) {
    return (
      <div className="flex min-h-screen items-center justify-center gap-3 text-foreground/70">
        <Spinner /> <span className="text-body-sm">Checking your role</span>
      </div>
    );
  }

  // The client-side check is for the SCREEN, not for the data. Every console route is gated on the
  // server and answers 403 regardless of what this renders; this only decides whether to draw a
  // console full of empty error panels or one sentence explaining why.
  if (!user || (user.role !== "support" && user.role !== "admin")) {
    return <NoAccess role={user?.role ?? null} />;
  }

  return (
    <SidebarProvider>
      <Sidebar collapsible="icon">
        <SidebarHeader>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton asChild size="lg">
                <Link href="/console">
                  <BrandIcon />
                  <span className="flex flex-col">
                    <span className="eyebrow text-primary-text">Northwind</span>
                    <span className="text-caption text-foreground/70">Staff console</span>
                  </span>
                </Link>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarHeader>

        <SidebarContent>
          <NavGroup label="The agent" items={AGENT_NAV} />
          <NavGroup label="The shop" items={SHOP_NAV} />
        </SidebarContent>

        <SidebarFooter>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton asChild tooltip="Back to the shop">
                <Link href="/">
                  <SupportIcon />
                  <span>Back to the shop</span>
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
            href="#console-main"
            className="sr-only focus:not-sr-only focus:rounded-control focus:bg-primary focus:px-3 focus:py-1.5 focus:text-body-sm focus:font-medium focus:text-primary-foreground"
          >
            Skip to content
          </a>
          <SidebarTrigger />
          <Separator orientation="vertical" className="mr-1 h-4" />
          <div className="flex items-center gap-2">
            <AuthorityIcon className="size-4 text-foreground/60" aria-hidden="true" />
            <span className="text-body-sm text-foreground">{user.email}</span>
            <Badge variant={user.role === "admin" ? "warning" : "primary"}>{user.role}</Badge>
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
        {/* Capped and centred. A seven-column table stretched across a 27-inch monitor puts a
            hand-span of empty space between the tool name and the timestamp on the same row, and
            the eye loses the line. 90rem is wide enough for the widest table here (the promo
            listing, with its notes column) and narrow enough that a row still reads as a row. */}
        <main id="console-main" className="mx-auto flex w-full max-w-[90rem] flex-1 flex-col gap-6 p-6">
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}
