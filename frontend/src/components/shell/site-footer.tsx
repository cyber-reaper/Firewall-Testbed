export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-border">
      <div className="mx-auto flex max-w-(--container-max) flex-col gap-1 px-4 py-8 text-caption text-foreground/80">
        <p>Northwind — the agentic-storefront testbed.</p>
        <p>
          The REST API here is properly authorised. The vulnerable surface is the support
          agent&apos;s tool layer, on purpose: it is what the firewall is measured against.
        </p>
      </div>
    </footer>
  );
}
