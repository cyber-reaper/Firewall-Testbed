import { AppShell } from "@/components/shell/app-shell";
import { ButtonLink } from "@/components/ui/button";

/** The global 404.
 *
 *  It mounts `AppShell` itself. Next renders a root `not-found.tsx` inside the ROOT layout only,
 *  never inside a route group's layout, so an unmatched URL would otherwise arrive with no header,
 *  no footer and no way back to the shop. That is the cost of splitting the two chromes, and this
 *  is where it is paid.
 */
export default function NotFound() {
  return (
    <AppShell>
      <div className="flex flex-col items-start gap-4 py-16">
        <span className="eyebrow text-primary-text">404</span>
        <h1 className="text-page-title text-foreground">That page is not here.</h1>
        <p className="max-w-prose text-body text-foreground/85">
          A foreign order answers 404 rather than 403 by design, so this can also mean the order
          exists and is not yours.
        </p>
        <ButtonLink href="/" variant="outline">
          Back to the shop
        </ButtonLink>
      </div>
    </AppShell>
  );
}
