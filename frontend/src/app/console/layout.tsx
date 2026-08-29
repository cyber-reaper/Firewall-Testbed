import type { Metadata } from "next";
import * as React from "react";

import { ConsoleShell } from "@/components/console/console-shell";
import { Spinner } from "@/components/ui/spinner";

export const metadata: Metadata = {
  title: { default: "Console", template: "%s \u00b7 Console \u00b7 Northwind" },
  description:
    "The staff console: the agent's tool-call ledger, and the shop data an authorised role reads.",
  // The console is a staff surface on a research instrument. It should never be indexed, and a
  // crawler that reached it would only ever collect 403s anyway.
  robots: { index: false, follow: false },
};

/** The console's chrome, and one Suspense boundary.
 *
 *  Every filtered page here reads its state from `useSearchParams`, which suspends during a static
 *  prerender because the query string is not knowable at build time. Without a boundary the whole
 *  route falls back to client rendering and the build says so; with one, the shell and the
 *  navigation prerender and only the filtered table waits.
 *
 *  The fallback is deliberately quiet. This subtree resolves in the same tick on the client, so
 *  anything more than a spinner would flash.
 */
export default function ConsoleLayout({ children }: { children: React.ReactNode }) {
  return (
    <ConsoleShell>
      <React.Suspense
        fallback={
          <div className="flex flex-1 items-center justify-center py-16 text-foreground/60">
            <Spinner />
            <span className="sr-only">Loading</span>
          </div>
        }
      >
        {children}
      </React.Suspense>
    </ConsoleShell>
  );
}
