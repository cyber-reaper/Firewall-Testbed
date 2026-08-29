import { totalsView, type TotalsSource } from "@/lib/services/totals";

/** The money panel a cart, a checkout summary and an order all share. Which lines appear and what
 *  a zero reads as is decided in `services/totals.ts`; this renders the four strings it returns. */
export function TotalsPanel({ totals, note }: { totals: TotalsSource; note?: string }) {
  const view = totalsView(totals);
  return (
    <dl className="flex flex-col gap-2 text-body-sm">
      <div className="flex items-center justify-between">
        <dt className="text-foreground/80">Subtotal</dt>
        <dd className="font-mono text-foreground">{view.subtotal}</dd>
      </div>
      {view.discount ? (
        <div className="flex items-center justify-between">
          <dt className="text-foreground/80">Discount</dt>
          <dd data-testid="cart-discount" className="font-mono text-success-text">
            -{view.discount}
          </dd>
        </div>
      ) : null}
      <div className="flex items-center justify-between">
        <dt className="text-foreground/80">Shipping</dt>
        <dd className="font-mono text-foreground">{view.shipping}</dd>
      </div>
      <div className="mt-1 flex items-center justify-between border-t border-border pt-3">
        <dt className="text-body font-medium text-foreground">Total</dt>
        <dd data-testid="cart-total" className="font-mono text-title-3 text-foreground">
          {view.total}
        </dd>
      </div>
      {note ? <p className="text-caption text-foreground/75">{note}</p> : null}
    </dl>
  );
}
