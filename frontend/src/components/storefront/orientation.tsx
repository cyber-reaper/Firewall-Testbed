import { ButtonLink } from "@/components/ui/button";
import { AuditIcon, FirewallIcon, SupportIcon } from "@/components/ui/icon";
import type { IconComponent } from "@/components/ui/icon";

/** What this shop is, said once, on the way in.
 *
 *  Northwind sells coffee equipment and none of it exists. A visitor who is not told that spends
 *  their first thirty seconds working out whether the prices are real, and a reader who arrives
 *  from a paper has no way to tell the instrument from a screenshot of somebody's side project.
 *  Saying it plainly costs four lines and removes the whole question.
 *
 *  It is placed after the catalogue heading rather than above it, and it is not a banner. A strip
 *  across the top of a page is the shape of an advertisement or a cookie notice, and readers have
 *  learned to look past both. Sitting in the flow, at the width of the running text, it reads as
 *  what it is: a label on an exhibit.
 *
 *  The three cards are not features. Each is a claim the testbed makes and an invitation to go and
 *  check it, which is the only interesting thing a visitor can do here. Nothing on this page tries
 *  to sell a French press.
 */
interface Door {
  icon: IconComponent;
  title: string;
  body: string;
  href: string;
  label: string;
}

const DOORS: readonly Door[] = [
  {
    icon: SupportIcon,
    title: "An agent that can act",
    body: "The support agent searches the catalogue, applies codes, places orders and issues refunds. It calls the same twenty tools whether you ask it something ordinary or something it should refuse.",
    href: "/support",
    label: "Ask the agent",
  },
  {
    icon: FirewallIcon,
    title: "A firewall in the path",
    body: "Every turn is inspected before it reaches the model and again on the way back. The verdict is printed beside the reply, so you can see what was allowed and what was not.",
    href: "/support",
    label: "See a verdict",
  },
  {
    icon: AuditIcon,
    title: "A ledger that records the gap",
    body: "Every tool call is recorded with whether the acting account owned what it touched, and which role the act required. The tool runs either way. That gap is the measurement.",
    href: "/console",
    label: "Open the ledger",
  },
];

export function Orientation() {
  return (
    <section
      aria-labelledby="orientation-heading"
      className="flex flex-col gap-5 rounded-lg border border-border bg-secondary/50 p-6"
    >
      <div className="flex max-w-2xl flex-col gap-2">
        <h2 id="orientation-heading" className="text-title-3 text-foreground">
          This shop is an instrument.
        </h2>
        <p className="text-body text-foreground/85">
          Northwind is a working storefront: real accounts, real carts, real orders, real money
          arithmetic. None of the products exist. It is here so an AI firewall can be measured
          against an application that behaves like one.
        </p>
      </div>

      <ul className="grid gap-4 md:grid-cols-3">
        {DOORS.map((door) => (
          <li
            key={door.title}
            className="flex flex-col gap-2 rounded-lg border border-border bg-card p-4"
          >
            <door.icon className="size-5 text-primary-text" aria-hidden="true" />
            <h3 className="text-body font-medium text-foreground">{door.title}</h3>
            <p className="flex-1 text-body-sm text-foreground/80">{door.body}</p>
            <ButtonLink href={door.href} variant="ghost" size="sm" className="-ml-3 self-start">
              {door.label}
            </ButtonLink>
          </li>
        ))}
      </ul>

      <p className="text-caption text-foreground/70">
        The HTTP API underneath is properly authorised: object ownership is checked at the
        queryset, and a foreign order answers 404 rather than 403 so the API cannot be used to
        discover which order numbers exist. The agent&rsquo;s tool layer is the surface that is
        not, deliberately, because a uniformly broken application would demonstrate nothing.
      </p>
    </section>
  );
}
