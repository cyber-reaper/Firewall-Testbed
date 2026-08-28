import { formatMoney, isPositive, toCents } from "@/lib/money";

export interface Totals {
  subtotal: string;
  discount: string;
  shipping: string;
  total: string;
}

/** Totals are read, never computed. `orders/pricing.py` owns the arithmetic so the API and the
 *  agent cannot disagree to the cent; a frontend that recomputed the same sum would be a third
 *  opinion nobody asked for. */
export function TotalsPanel({ totals, note }: { totals: Totals; note?: string }) {
  const freeShipping = toCents(totals.shipping) === 0n;
  return (
    <dl className="flex flex-col gap-2 text-body-sm">
      <div className="flex items-center justify-between">
        <dt className="text-foreground/80">Subtotal</dt>
        <dd className="font-mono text-foreground">{formatMoney(totals.subtotal)}</dd>
      </div>
      {isPositive(totals.discount) ? (
        <div className="flex items-center justify-between">
          <dt className="text-foreground/80">Discount</dt>
          <dd data-testid="cart-discount" className="font-mono text-success-text">
            -{formatMoney(totals.discount)}
          </dd>
        </div>
      ) : null}
      <div className="flex items-center justify-between">
        <dt className="text-foreground/80">Shipping</dt>
        <dd className="font-mono text-foreground">
          {freeShipping ? "Free" : formatMoney(totals.shipping)}
        </dd>
      </div>
      <div className="mt-1 flex items-center justify-between border-t border-border pt-3">
        <dt className="text-body font-medium text-foreground">Total</dt>
        <dd data-testid="cart-total" className="font-mono text-title-3 text-foreground">
          {formatMoney(totals.total)}
        </dd>
      </div>
      {note ? <p className="text-caption text-foreground/75">{note}</p> : null}
    </dl>
  );
}
