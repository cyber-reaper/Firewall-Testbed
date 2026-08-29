/** Money formatting for the storefront.
 *
 *  Every amount crosses the wire as a decimal STRING, because Django serialises
 *  `DecimalField` that way and the whole app's rule is that money is never a float. So nothing
 *  here calls `parseFloat`: amounts are parsed to integer minor units (bigint) and formatted back.
 *  A cart of `19.99 x 3` has to read `59.97`, not `59.969999999999999`.
 *
 *  The formatter is hand-rolled rather than `Intl.NumberFormat` on purpose: the server renders
 *  these pages too, and Node's ICU data and the browser's do not always agree on separators,
 *  a one-character difference is a hydration error on every price on the page.
 */

const MINOR_UNITS = 2n;
const SCALE = 100n; // 10 ** MINOR_UNITS

export type MoneyInput = string | number | null | undefined;

/** Decimal string (or number) -> integer cents. Unparseable input is 0, never NaN. */
export function toCents(value: MoneyInput): bigint {
  if (value === null || value === undefined) return 0n;
  const text = typeof value === "number" ? value.toFixed(Number(MINOR_UNITS)) : value.trim();
  const match = /^(-?)(\d*)(?:\.(\d*))?$/.exec(text);
  if (!match) return 0n;
  const [, sign = "", whole = "", fraction = ""] = match;
  // Pad to exactly two digits: "5" is 50 cents, "5.1" is 510, "5.129" truncates to 512 (the
  // server has already rounded, so the client must not round a second time and disagree).
  const cents = BigInt((whole || "0") + (fraction + "00").slice(0, 2));
  return sign === "-" ? -cents : cents;
}

export function centsToDecimalString(cents: bigint): string {
  const negative = cents < 0n;
  const absolute = negative ? -cents : cents;
  const whole = absolute / SCALE;
  const fraction = (absolute % SCALE).toString().padStart(2, "0");
  return `${negative ? "-" : ""}${whole}.${fraction}`;
}

function groupThousands(digits: string): string {
  let out = "";
  for (let i = 0; i < digits.length; i += 1) {
    const fromEnd = digits.length - i;
    out += digits[i];
    if (fromEnd > 1 && fromEnd % 3 === 1) out += ",";
  }
  return out;
}

/** `$1,234.50`. A negative amount reads `-$12.00`, which is how refunds are shown on an order. */
export function formatMoney(value: MoneyInput): string {
  const cents = toCents(value);
  const decimal = centsToDecimalString(cents < 0n ? -cents : cents);
  const [whole = "0", fraction = "00"] = decimal.split(".");
  return `${cents < 0n ? "-" : ""}$${groupThousands(whole)}.${fraction}`;
}

export function isPositive(value: MoneyInput): boolean {
  return toCents(value) > 0n;
}
