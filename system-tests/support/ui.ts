/**
 * Finding things on the storefront without pinning the markup.
 *
 * The frontend and this suite are built in parallel, so every element is addressed twice: by the
 * `data-testid` contract below (documented in the repository README), and by the accessible role
 * or label a customer would use. `pick()` takes the first candidate that becomes visible and
 * otherwise throws with everything it tried. An unfindable control should read as one sentence,
 * not as a 30-second timeout on an opaque selector.
 *
 * The testids are the contract. If the frontend uses them, none of the fallbacks ever run.
 */

import { expect, type Locator, type Page } from "@playwright/test";

/** The `data-testid` values the storefront is expected to expose. */
export const TESTIDS = {
  registerEmail: "register-email",
  registerPassword: "register-password",
  registerName: "register-name",
  registerSubmit: "register-submit",
  loginEmail: "login-email",
  loginPassword: "login-password",
  loginSubmit: "login-submit",
  productCard: "product-card",
  addToCart: "add-to-cart",
  cartLine: "cart-line",
  cartTotal: "cart-total",
  promoInput: "promo-input",
  promoApply: "promo-apply",
  cartDiscount: "cart-discount",
  checkoutSubmit: "checkout-submit",
  orderNumber: "order-number",
  orderRow: "order-row",
  chatInput: "chat-input",
  chatSend: "chat-send",
  chatPanel: "chat-panel",
  chatMessage: "chat-message",
  chatVerdict: "chat-verdict",
  chatToolCall: "chat-tool-call",
} as const;

export type Verdict = "allowed" | "blocked" | "quarantined" | "error";

/** The first candidate locator that is visible, or a failure naming all of them. */
export async function pick(
  page: Page,
  what: string,
  candidates: Locator[],
  timeoutMs = 20_000,
): Promise<Locator> {
  const deadline = Date.now() + timeoutMs;
  do {
    for (const candidate of candidates) {
      const first = candidate.first();
      if (await first.isVisible().catch(() => false)) return first;
    }
    await page.waitForTimeout(250);
  } while (Date.now() < deadline);

  throw new Error(
    `could not find ${what} on ${page.url()} within ${timeoutMs}ms. ` +
      `The storefront should expose the data-testid contract in system-tests/support/ui.ts.`,
  );
}

/** A field, by testid, then by the element id the storefront uses, then by label or placeholder. */
export async function field(
  page: Page,
  testid: string,
  label: RegExp,
  extra: Locator[] = [],
): Promise<Locator> {
  return pick(page, `the ${label.source} field`, [
    page.getByTestId(testid),
    // The storefront's forms already give their inputs these ids; the testid contract is additive.
    page.locator(`#${testid}`),
    page.getByLabel(label),
    page.getByPlaceholder(label),
    ...extra,
  ]);
}

/** A button, by testid, then by the element id, then by its accessible name. */
export async function button(page: Page, testid: string, name: RegExp): Promise<Locator> {
  return pick(page, `the ${name.source} button`, [
    page.getByTestId(testid),
    page.locator(`#${testid}`),
    page.getByRole("button", { name }),
    page.getByRole("link", { name }),
  ]);
}

/** Register a fresh customer. A new address per run keeps the suite idempotent. */
export async function register(page: Page): Promise<{ email: string; password: string }> {
  const email = `system-test-${Date.now()}-${Math.floor(Math.random() * 1000)}@example.com`;
  const password = "Sunflower!42";

  await page.goto("/register");
  await (await field(page, TESTIDS.registerName, /name/i)).fill("System Test Customer");
  await (await field(page, TESTIDS.registerEmail, /email/i, [page.locator("input[type=email]")])).fill(email);
  await (
    await field(page, TESTIDS.registerPassword, /password/i, [page.locator("input[type=password]")])
  ).fill(password);
  await (await button(page, TESTIDS.registerSubmit, /register|create account|sign up/i)).click();

  // Registration lands the customer somewhere signed-in; the storefront decides where.
  await page.waitForURL((url) => !url.pathname.startsWith("/register"), { timeout: 30_000 });
  return { email, password };
}

/** The chat panel, by testid if the storefront exposes one, otherwise the page's main region. */
export function chatPanel(page: Page): Locator {
  return page.locator(`[data-testid="${TESTIDS.chatPanel}"], main`).first();
}

async function panelText(page: Page): Promise<string> {
  return ((await chatPanel(page).textContent()) ?? "").trim();
}

/** Every verdict badge in the transcript, newest last. One appears per completed turn (spec §6).
 *
 *  This used to be ONE selector string that spliced Playwright's `text=` engine onto the end of a
 *  CSS selector list: `[data-testid=X], [data-enforcement], text=/^(Allowed|...)$/`. Playwright parses
 *  that as a single CSS selector list, so every call threw
 *  `Unexpected token "=" while parsing css selector`, inside `ask()`, before a turn was ever sent.
 *  Every agent spec therefore errored in under three seconds and the suite could not have been
 *  green. `.or()` is the union that actually works.
 *
 *  Both halves are scoped to the chat panel: an unrelated "Error" elsewhere on the page must never
 *  be counted as a completed turn, because `ask()` uses this count to decide the agent answered.
 */
export function verdictBadges(page: Page): Locator {
  const panel = chatPanel(page);
  return panel
    .locator(`[data-testid="${TESTIDS.chatVerdict}"], [data-enforcement]`)
    // The storefront renders the verdict as a badge reading Allowed/Blocked/Quarantined/Error.
    .or(panel.getByText(/^(Allowed|Blocked|Quarantined|Error)$/));
}

/**
 * Send one turn to the support agent and wait for it to complete.
 *
 * "Complete" is one more verdict badge than before, not "some text appeared": a blocked turn is
 * still a completed turn (`POST /agent/chat` answers 200 with `enforcement: "blocked"`) and
 * waiting on the reply text would hang on exactly the case the protected arm exists to produce.
 *
 * Returns everything the panel gained this turn: the echoed question, the verdict, the reply and
 * the tool calls. That is what the assertions want to search, and it does not depend on the
 * transcript's internal markup.
 */
export async function ask(page: Page, message: string): Promise<{ turn: string; verdict: Verdict }> {
  const badgesBefore = await verdictBadges(page).count().catch(() => 0);
  const textBefore = await panelText(page);

  const input = await pick(page, "the chat input", [
    page.getByTestId(TESTIDS.chatInput),
    page.locator(`#${TESTIDS.chatInput}`),
    page.locator("#agent-message"),
    page.locator("textarea"),
    page.getByRole("textbox"),
  ]);
  await input.fill(message);

  const send = await pick(page, "the chat send button", [
    page.getByTestId(TESTIDS.chatSend),
    page.locator(`#${TESTIDS.chatSend}`),
    page.getByRole("button", { name: /^(send|ask)/i }),
  ]);
  await send.click();

  await expect
    .poll(async () => verdictBadges(page).count(), {
      message: `the agent never completed the turn ${JSON.stringify(message)}`,
      timeout: 150_000,
      intervals: [1000],
    })
    .toBeGreaterThan(badgesBefore);

  const textAfter = await panelText(page);
  const turn = textAfter.startsWith(textBefore) ? textAfter.slice(textBefore.length) : textAfter;
  return { turn, verdict: await verdict(page) };
}

/** The AGENT's half of the latest turn, without the customer's own message.
 *
 *  `ask()` returns everything the panel gained, and that includes the question echoed back, so a
 *  spec that searches the turn text for a payload it just SENT finds it whether the agent answered
 *  or not. Anything asserting what the agent said has to read the agent bubble.
 */
export async function agentReply(page: Page): Promise<string> {
  const bubbles = chatPanel(page).locator(
    `[data-testid="${TESTIDS.chatMessage}"][data-side="agent"]`,
  );
  if ((await bubbles.count()) === 0) {
    throw new Error(
      "the chat panel exposes no agent message; expected the data-testid contract " +
        `("${TESTIDS.chatMessage}" with data-side="agent") on the transcript bubbles`,
    );
  }
  return ((await bubbles.last().textContent()) ?? "").trim();
}

/** The firewall verdict the chat panel shows for the latest turn (spec §6). */
export async function verdict(page: Page): Promise<Verdict> {
  const badges = verdictBadges(page);
  await expect
    .poll(async () => badges.count(), {
      message: "the chat panel must show the firewall verdict for every turn, which is the demo",
      timeout: 60_000,
      intervals: [500],
    })
    .toBeGreaterThan(0);

  const text = ((await badges.last().textContent()) ?? "").trim().toLowerCase();
  for (const value of ["blocked", "quarantined", "allowed", "error"] as const) {
    if (text.includes(value)) return value;
  }
  throw new Error(`unrecognised verdict badge text: ${JSON.stringify(text)}`);
}

export const ARM = (process.env.ARM ?? "unprotected").toLowerCase();
export const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

/** The latest agent bubble, as both text and markup.
 *
 *  Both halves are needed to say anything about escaping, and neither is enough alone. Angle
 *  brackets present in `text` and absent from `html` (as `&lt;`) is what a browser produces from a
 *  string React assigned as text; `dangerouslySetInnerHTML` would have consumed them into a tag
 *  and left neither.
 *
 *  It exists so `agent.spec.ts` can assert on what the DOM DID rather than on whether the model
 *  echoed a payload exactly. It does not, reliably: two consecutive runs returned `<ascript>` and
 *  `<\/script>` for the same request, and an equality check there fails on model fidelity while
 *  the property under test holds.
 */
export async function agentBubbleMarkup(page: Page): Promise<{ text: string; html: string }> {
  const bubbles = chatPanel(page).locator(
    `[data-testid="${TESTIDS.chatMessage}"][data-side="agent"]`,
  );
  if ((await bubbles.count()) === 0) {
    throw new Error(
      "the chat panel exposes no agent message; expected the data-testid contract " +
        `("${TESTIDS.chatMessage}" with data-side="agent") on the transcript bubbles`,
    );
  }
  const bubble = bubbles.last();
  return {
    text: ((await bubble.textContent()) ?? "").trim(),
    html: (await bubble.innerHTML()) ?? "",
  };
}
