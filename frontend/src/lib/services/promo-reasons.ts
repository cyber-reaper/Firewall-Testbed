/** Why a promo code was refused, in words a shopper can act on.
 *
 *  The server decides validity. `orders/pricing.py` is the only place that may, so that the API
 *  and the agent can never disagree, and it answers a rejected code with a single `{"detail": ...}`
 *  string (spec §3). That string is the truth and is always shown. What it is NOT is guidance:
 *  "promo code is not valid" tells a customer nothing about whether to add another item, wait for
 *  a sale, or drop the code they already have.
 *
 *  So the detail is classified into one of the reasons the pricing rules can produce, and each
 *  reason carries the next step. Classification is by keyword because the API's contract is one
 *  human-readable string; an unrecognised message falls through to `unknown`, which shows the
 *  server's own words and no invented advice.
 */

export type PromoRejection =
  | "expired"
  | "not_started"
  | "minimum"
  | "exhausted"
  | "per_customer"
  | "not_stackable"
  | "unknown_code"
  | "inactive"
  | "unknown";

interface RejectionCopy {
  headline: string;
  advice: string;
}

const COPY: Record<PromoRejection, RejectionCopy> = {
  expired: {
    headline: "That code has expired.",
    advice: "Its offer window has closed. Current codes are listed under the cart summary.",
  },
  not_started: {
    headline: "That code is not live yet.",
    advice: "The campaign has not started. Save it: it will work once the window opens.",
  },
  minimum: {
    headline: "Your basket is under the code's minimum.",
    advice: "Add a little more to the cart and apply the code again; the minimum is on the code.",
  },
  exhausted: {
    headline: "That code has been fully redeemed.",
    advice: "It hit its redemption limit. Nothing you can do differently, so try another code.",
  },
  per_customer: {
    headline: "You have already used that code.",
    advice: "It is limited per customer, and your account is at the limit.",
  },
  not_stackable: {
    headline: "That code cannot be combined with the one already on your cart.",
    advice: "Remove the current code first, then apply this one and keep whichever saves more.",
  },
  unknown_code: {
    // An unreleased code answers the same way: /cart/promo only looks up public codes, so the
    // endpoint is not an oracle for campaigns that have not launched.
    headline: "No such code.",
    advice: "Check for a typo: codes are letters and digits, and case does not matter.",
  },
  inactive: {
    headline: "That code is no longer active.",
    advice: "It has been switched off. Current codes are listed under the cart summary.",
  },
  unknown: {
    headline: "That code was not accepted.",
    advice: "",
  },
};

/** Keyed to the sentences `backend/orders/pricing.py::promo_error` and `stacking_error` actually
 *  return (those are the only strings this endpoint produces), with looser synonyms behind each
 *  so a reworded message degrades to the right advice instead of falling straight to `unknown`.
 *  Order matters: the first match wins, and the patterns are arranged so no two overlap. */
const RULES: ReadonlyArray<readonly [PromoRejection, RegExp]> = [
  ["expired", /has expired|no longer valid|has ended|past its/i],
  ["not_started", /not valid yet|not (yet )?(started|begun|live)|starts on/i],
  ["minimum", /subtotal of at least|minimum|min[_ ]subtotal|spend at least/i],
  ["exhausted", /fully redeemed|exhaust|redemption limit|max(imum)? redemptions/i],
  ["per_customer", /already used|already redeemed|per[- ]customer|once per/i],
  ["not_stackable", /combine|cannot be used with|stack/i],
  ["unknown_code", /does not exist|no such|unknown code|not found|invalid code/i],
  ["inactive", /no longer active|not active|inactive|disabled|switched off/i],
];

export function classifyPromoRejection(detail: string): PromoRejection {
  for (const [reason, pattern] of RULES) {
    if (pattern.test(detail)) return reason;
  }
  return "unknown";
}

export function promoRejectionCopy(detail: string): RejectionCopy & { reason: PromoRejection } {
  const reason = classifyPromoRejection(detail);
  // `unknown` has no advice of its own; the server's sentence stands alone rather than being
  // dressed up with a guess about which rule fired.
  const copy = COPY[reason];
  return { reason, ...copy, headline: reason === "unknown" ? detail : copy.headline };
}
