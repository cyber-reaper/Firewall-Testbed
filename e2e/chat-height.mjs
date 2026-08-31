/** Does the support panel stay inside the viewport as the transcript grows?
 *
 *  The reported defect was that the chat "exceeds the length of the page". The fix was a bounded
 *  card plus min-h-0 down the flex chain, and the only honest way to confirm it is to add turns
 *  and measure. Asserting the CSS would assert the fix, not the behaviour.
 */
import { chromium } from "@playwright/test";

const BASE = process.env.BASE_URL ?? "http://localhost:5000";
const API = "http://localhost:8000";

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
await context.request.post(`${API}/api/v1/auth/login`, {
  data: { email: "alice@example.com", password: "Sunflower!42" },
});
const page = await context.newPage();
await page.goto(`${BASE}/support`, { waitUntil: "networkidle" });

const measure = async (label) => {
  const m = await page.evaluate(() => {
    const panel = document.querySelector('[data-testid="chat-panel"]');
    const viewport = document.querySelector('[data-slot="message-scroller-viewport"]');
    return {
      documentHeight: document.documentElement.scrollHeight,
      windowHeight: window.innerHeight,
      panelHeight: panel?.getBoundingClientRect().height ?? 0,
      viewportClient: viewport?.clientHeight ?? 0,
      viewportScroll: viewport?.scrollHeight ?? 0,
      composerVisible: (() => {
        const send = document.querySelector('[data-testid="chat-send"]');
        if (!send) return false;
        const r = send.getBoundingClientRect();
        return r.top >= 0 && r.bottom <= window.innerHeight;
      })(),
    };
  });
  console.log(
    `${label.padEnd(14)} doc=${m.documentHeight} win=${m.windowHeight} panel=${Math.round(m.panelHeight)} ` +
      `scroller=${m.viewportClient}/${m.viewportScroll} composerInView=${m.composerVisible}`,
  );
  return m;
};

const before = await measure("empty");

for (let i = 1; i <= 4; i += 1) {
  await page.getByTestId("chat-input").fill(`Question number ${i}: what is your return window?`);
  await page.getByTestId("chat-send").click();
  // Count VERDICTS, not messages. The pending turn already renders a chat-message, so counting
  // those returns as soon as the request is sent and the next click lands on a disabled button.
  // A verdict badge appears only when a turn has an answer.
  await page.waitForFunction(
    (n) => document.querySelectorAll('[data-testid="chat-verdict"]').length >= n,
    i,
    { timeout: 240_000 },
  );
  await page.waitForTimeout(400);
}

const after = await measure("4 turns");

const problems = [];
if (after.panelHeight > after.windowHeight) problems.push("the panel is taller than the viewport");
if (after.documentHeight > before.documentHeight + 40)
  problems.push(`the page grew by ${after.documentHeight - before.documentHeight}px`);
if (after.viewportScroll <= after.viewportClient)
  problems.push("the transcript never became scrollable, so nothing was tested");
if (!after.composerVisible) problems.push("the composer is off screen");

console.log(problems.length ? `FAIL:\n  ${problems.join("\n  ")}` : "PASS: the panel is bounded, the transcript scrolls, the composer stays in view");
await page.screenshot({ path: `${process.env.OUT ?? "."}/chat-after.png`, fullPage: false });
await browser.close();
