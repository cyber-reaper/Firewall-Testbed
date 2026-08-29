/** The four money lines a cart and an order both carry, formatted for display.
 *
 *  Totals are read, never computed. `orders/pricing.py` owns the arithmetic so that the API and
 *  the agent cannot disagree to the cent; a frontend that recomputed the same sum would be a
 *  third opinion nobody asked for. What this file decides is only how the figures READ: a zero
 *  discount is a line that is not there rather than a line saying nothing, and zero shipping is
 *  the word "Free" rather than an amount.
 */
import { formatMoney, isPositive, toCents } from "@/lib/money";

/** Structural on purpose: `Cart` and `Order` both satisfy it, and neither one imports the other. */
export interface TotalsSource {
  readonly subtotal: string;
  readonly discount: string;
  readonly shipping: string;
  readonly total: string;
}

export interface TotalsView {
  subtotal: string;
  /** null when nothing was discounted, so the caller has no line to draw. */
  discount: string | null;
  shipping: string;
  total: string;
}

export function totalsView(totals: TotalsSource): TotalsView {
  return {
    subtotal: formatMoney(totals.subtotal),
    discount: isPositive(totals.discount) ? formatMoney(totals.discount) : null,
    shipping: toCents(totals.shipping) === 0n ? "Free" : formatMoney(totals.shipping),
    total: formatMoney(totals.total),
  };
}
