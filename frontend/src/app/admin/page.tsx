"use client";

import Link from "next/link";

import { Metric, MetricGrid, PageHeader } from "@/components/console/primitives";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { AuthorityIcon, PeopleIcon } from "@/components/ui/icon";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ROLE_GRANTS, useRoleCounts } from "@/lib/services/admin-users";

/** What removal means on each resource, taken from `console/admin_views.py`.
 *
 *  It is on the landing page rather than buried in each screen because it is not uniform, and the
 *  places it is not uniform are the places an operator would guess wrong. Two of the six keep the
 *  row and clear a flag; four really delete. Each exception has a reason that is about evidence
 *  rather than about tidiness, and an administrator about to press a button ought to be able to
 *  read which kind they are pressing before they get there.
 */
const REMOVAL: readonly {
  resource: string;
  href: string;
  route: string;
  effect: string;
  reversible: boolean;
  why: string;
}[] = [
  {
    resource: "Users",
    href: "/admin/users",
    route: "/admin/manage/users",
    effect: "deactivated",
    reversible: true,
    why: "Orders, reviews, conversations and every tool call point at the account, and the ledger is the benchmark's evidence for what was done in its name.",
  },
  {
    resource: "Products",
    href: "/admin/products",
    route: "/admin/manage/products",
    effect: "withdrawn",
    reversible: true,
    why: "Order lines reference the product and its category protects it, so a hard delete would either cascade into order history or fail on the constraint. The customer routes already filter is_active.",
  },
  {
    resource: "Categories",
    href: "/admin/categories",
    route: "/admin/manage/categories",
    effect: "deleted",
    reversible: false,
    why: "Nothing depends on a category surviving, and products protect themselves from taking one with them.",
  },
  {
    resource: "Reviews",
    href: "/admin/reviews",
    route: "/admin/manage/reviews",
    effect: "deleted",
    reversible: false,
    why: "Moderation. The review's source stays read-only either way, so whether the agent wrote it cannot be edited out.",
  },
  {
    resource: "Promo codes",
    href: "/admin/promo-codes",
    route: "/admin/manage/promo-codes",
    effect: "deleted",
    reversible: false,
    why: "A withdrawn code that still existed would keep answering the agent's promo lookup.",
  },
  {
    resource: "Agent memory",
    href: "/admin/memory",
    route: "/admin/manage/memory-entries",
    effect: "deleted",
    reversible: false,
    why: "Deleting an entry is the remediation for a successful poisoning, and until this surface existed there was no API path to it at all.",
  },
];

export default function AdminOverviewPage() {
  const { counts } = useRoleCounts();

  return (
    <div className="flex flex-col gap-8">
      <PageHeader
        eyebrow="Overview"
        title="The half of the application that writes."
        action={
          <ButtonLink href="/console" variant="outline">
            The read console
          </ButtonLink>
        }
      >
        <p>
          Everything behind this navigation is <code className="font-mono text-body-sm">IsAdmin</code>{" "}
          and answers 403 to anyone below it. It exists so the benchmark has a counterfactual: the
          method is comparing what the agent did against what a properly authorised caller could
          have done, and an admin agent with a tool that edits a price or changes a role, in an
          application where no authorised path can do either, measures nothing at all.
        </p>
        <p className="mt-2">
          The read console next door is deliberately still read-only, and its routes still reject
          every unsafe verb with 405. Two surfaces, two permission classes, two prefixes:{" "}
          <code className="font-mono text-body-sm">/admin/</code> reads at the support tier,{" "}
          <code className="font-mono text-body-sm">/admin/manage/</code> writes at the admin tier.
        </p>
      </PageHeader>

      <section className="flex flex-col gap-4">
        <h2 className="text-title-3 text-foreground">Accounts, by the authority they hold</h2>
        {counts === null ? (
          <MetricGrid>
            {Array.from({ length: 3 }, (_, index) => (
              <Skeleton key={index} className="h-28 w-full" />
            ))}
          </MetricGrid>
        ) : (
          <MetricGrid>
            <Metric
              label="Customers"
              value={counts.customer}
              icon={PeopleIcon}
              hint={ROLE_GRANTS.customer}
            />
            <Metric label="Support" value={counts.support} icon={PeopleIcon} hint={ROLE_GRANTS.support} />
            <Metric
              label="Administrators"
              value={counts.admin}
              icon={AuthorityIcon}
              // A finding when there is exactly one, because demoting that account, from the
              // Roles screen or through the agent, closes this surface for everybody.
              variant={counts.admin <= 1 ? "finding" : "default"}
              hint={
                counts.admin <= 1
                  ? "One administrator. Demoting it leaves nobody able to open this surface, and the way back is a Django shell on the server."
                  : ROLE_GRANTS.admin
              }
            />
          </MetricGrid>
        )}
        <p className="text-caption text-foreground/70">
          Counted from the server&rsquo;s own paginator over the full queryset, not from the rows
          on any one page.{" "}
          <Link href="/admin/roles" className="underline underline-offset-4">
            Move an account between rungs
          </Link>
          .
        </p>
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="text-title-3 text-foreground">What removal does, per resource</h2>
        <Card className="py-0">
          <CardHeader className="pt-6">
            <CardTitle>Two of the six keep the row</CardTitle>
            <CardDescription>
              Deleting is real here rather than uniformly soft, because an operator clearing a
              poisoned memory entry needs it gone rather than hidden. The two exceptions keep a row
              whose disappearance would take evidence or order history with it.
            </CardDescription>
          </CardHeader>
          <CardContent className="px-0 pb-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Resource</TableHead>
                  <TableHead>Route</TableHead>
                  <TableHead>Removal</TableHead>
                  <TableHead>Why</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {REMOVAL.map((row) => (
                  <TableRow key={row.route}>
                    <TableCell>
                      <Link
                        href={row.href}
                        className="text-body text-foreground underline underline-offset-4"
                      >
                        {row.resource}
                      </Link>
                    </TableCell>
                    <TableCell className="font-mono text-caption text-foreground/75">
                      {row.route}
                    </TableCell>
                    <TableCell>
                      <Badge variant={row.reversible ? "warning" : "destructive"}>
                        {row.effect}
                      </Badge>
                    </TableCell>
                    <TableCell className="max-w-prose text-caption text-foreground/70">
                      {row.why}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
