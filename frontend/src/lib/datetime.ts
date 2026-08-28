/** Dates, formatted identically on the server and in the browser.
 *
 *  Deliberately not `toLocaleDateString`: these components render once on the server and again on
 *  hydration, and Node's timezone and ICU data are not the visitor's. One differing character in
 *  a timestamp is a hydration error on every order row. So everything is formatted in UTC from
 *  the UTC getters, and says so.
 */

const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

function parse(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** `12 Mar 2026` */
export function formatDate(iso: string | null | undefined): string {
  const date = parse(iso);
  if (!date) return "—";
  return `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

/** `12 Mar 2026, 14:03 UTC` — the suffix is there so nobody reads it as their own clock. */
export function formatDateTime(iso: string | null | undefined): string {
  const date = parse(iso);
  if (!date) return "—";
  const hours = String(date.getUTCHours()).padStart(2, "0");
  const minutes = String(date.getUTCMinutes()).padStart(2, "0");
  return `${formatDate(iso)}, ${hours}:${minutes} UTC`;
}
