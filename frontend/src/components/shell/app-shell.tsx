import * as React from "react";

import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";

/** The shell every route renders inside. `data-product="ai-firewall"` lives here rather than on
 *  <html> for two reasons: it is the app frame, and the token file's dark-mode override is
 *  `.dark [data-product]` — a descendant selector, so the product scope has to sit BELOW the
 *  element carrying `.dark`, which is <html>. */
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div data-product="ai-firewall" className="flex min-h-screen flex-col bg-background">
      <SiteHeader />
      <main className="mx-auto w-full max-w-(--container-max) flex-1 px-4 py-8">{children}</main>
      <SiteFooter />
    </div>
  );
}
