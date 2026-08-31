import type { Metadata } from "next";
import * as React from "react";

import { AdminShell } from "@/components/admin/admin-shell";
import { Spinner } from "@/components/ui/spinner";

export const metadata: Metadata = {
  title: { default: "Admin", template: "%s \u00b7 Admin \u00b7 Northwind" },
  description:
    "The staff write surface: the rows an administrator edits, and the authority each account holds.",
  // A write surface on a research instrument. It should never be indexed, and a crawler that
  // reached it would only ever collect 403s anyway.
  robots: { index: false, follow: false },
};

/** The admin console's chrome, and one Suspense boundary.
 *
 *  Same shape as `/console/layout.tsx` and for the same reason: every paginated screen here reads
 *  its page number from `useSearchParams`, which suspends during a static prerender because the
 *  query string is not knowable at build time. Without a boundary the whole route falls back to
 *  client rendering and the build says so; with one, the shell and the navigation prerender and
 *  only the table waits.
 */
export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <AdminShell>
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
    </AdminShell>
  );
}
