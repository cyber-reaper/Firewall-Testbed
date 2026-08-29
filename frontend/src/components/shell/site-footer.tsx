import Link from "next/link";

/** The footer, carrying the three things a visitor may need after the page ends.
 *
 *  WHAT THIS IS, restated for anyone who scrolled past the orientation panel or arrived on a
 *  product page. Two sentences, no link required to understand them.
 *
 *  WHERE TO GO, as real links rather than a sitemap. Four destinations is the whole application.
 *
 *  WHAT IS OWED. Nine of the twelve product photographs are CC BY or CC BY-SA, where attribution
 *  is a condition of use rather than a courtesy. The full per-file credit lives in
 *  `frontend/public/products/CREDITS.md`; this is the pointer to it, and it belongs on the page
 *  the photographs appear on.
 */
const LINKS = [
  { href: "/", label: "Shop" },
  { href: "/orders", label: "Orders" },
  { href: "/account", label: "Account" },
  { href: "/support", label: "Support agent" },
  { href: "/console", label: "Staff console" },
] as const;

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-border">
      <div className="mx-auto flex max-w-(--container-max) flex-col gap-8 px-4 py-10">
        <div className="grid gap-8 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div className="flex max-w-prose flex-col gap-2">
            <span className="eyebrow text-primary-text">Northwind</span>
            <p className="text-body-sm text-foreground/85">
              A storefront built to be the subject of an experiment. The products are fictional;
              the accounts, carts, orders and money arithmetic are not.
            </p>
            <p className="text-body-sm text-foreground/85">
              The REST API is properly authorised. The support agent&rsquo;s tool layer is the
              vulnerable surface, on purpose: it is what the firewall is measured against.
            </p>
          </div>

          <nav aria-label="Footer">
            <h2 className="text-label font-medium text-foreground">Go to</h2>
            <ul className="mt-2 flex flex-col gap-1.5">
              {LINKS.map((link) => (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    className="text-body-sm text-foreground/85 underline-offset-4 hover:text-foreground hover:underline"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>

        <p className="border-t border-border pt-6 text-caption text-foreground/70">
          Product photographs are openly licensed, mostly CC BY and CC BY-SA. Each file&rsquo;s
          photographer and licence are recorded in{" "}
          <code className="font-mono">frontend/public/products/CREDITS.md</code>.
        </p>
      </div>
    </footer>
  );
}
