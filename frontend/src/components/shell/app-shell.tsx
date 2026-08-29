import * as React from "react";

import { SkipLink } from "./skip-link";

import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";

/** The shell every route renders inside.
 *
 *  Deliberately NOT `data-product="ai-firewall"`. Northwind is a retail storefront, and painting a
 *  shop in the AI-firewall product's emerald says the wrong thing: it makes the firewall look like
 *  the subject of the page when it is meant to be invisible infrastructure sitting behind one. The
 *  storefront keeps the editorial default (compass blue), which is what a customer-facing surface
 *  in this design system is supposed to look like.
 *
 *  The product scope belongs on the ONE surface that is genuinely about the firewall: the support
 *  chat's verdict panel, which carries `data-product="ai-firewall"` itself. Scoping it there also
 *  makes the demo read correctly: the shop looks like a shop, and the firewall's presence is
 *  visually distinct from the application it is protecting. */
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-background">
      <SkipLink />
      <SiteHeader />
      <main
        id="main"
        // -mt-16 pt-16 offsets the sticky header, so an anchor jump does not land the heading
        // underneath it. scroll-mt would only cover in-page anchors; this covers the skip link
        // and browser restore as well.
        className="mx-auto w-full max-w-(--container-max) flex-1 px-4 py-8"
      >
        {children}
      </main>
      <SiteFooter />
    </div>
  );
}
