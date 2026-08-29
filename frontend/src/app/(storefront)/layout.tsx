import * as React from "react";

import { AppShell } from "@/components/shell/app-shell";
import { ProductGridSkeleton } from "@/components/storefront/states";

/** The shop's chrome: header, footer, one content column.
 *
 *  A route group rather than a path segment, so the URLs stay `/cart` and `/orders` rather than
 *  gaining a `/storefront` prefix that would appear in every screenshot and every citation.
 *
 *  The Suspense boundary is for `useSearchParams`, which the catalogue reads to keep the search
 *  and the category filter in the URL. During a static prerender the query string is not knowable,
 *  so without a boundary the whole route falls back to client rendering; with one, the header,
 *  footer and page frame prerender and only the grid waits. The fallback is the grid's own
 *  skeleton, so the page does not change shape when it arrives.
 */
export default function StorefrontLayout({ children }: { children: React.ReactNode }) {
  return (
    <AppShell>
      <React.Suspense fallback={<ProductGridSkeleton />}>{children}</React.Suspense>
    </AppShell>
  );
}
