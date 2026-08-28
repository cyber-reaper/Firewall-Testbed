/**
 * The customer journey, end to end: register → browse → add to cart → apply a promo → checkout →
 * see the order. Spec §7.
 *
 * One test, not six: the value of this spec is that the *sequence* works against a real Django
 * session and a real Next build, and a split-up version would need to rebuild the state each time
 * anyway. Money is asserted to the cent against the seeded catalogue, so a pricing regression that
 * the backend suite somehow missed still fails here, in the browser, where the customer sees it.
 */

import { expect, test } from "@playwright/test";
import { button, field, pick, register, TESTIDS } from "../support/ui";

test.describe("storefront", () => {
  test("register, shop, discount, check out, and see the order", async ({ page }) => {
    const { email } = await register(page);

    // ── browse ──────────────────────────────────────────────────────────────────────────────
    await page.goto("/");
    const grinder = await pick(page, "the burr grinder on the storefront", [
      page.getByRole("link", { name: /conical burr grinder/i }),
      page.getByTestId(TESTIDS.productCard).filter({ hasText: /burr grinder/i }),
      page.getByText(/conical burr grinder/i),
    ]);
    await grinder.click();
    await page.waitForURL(/\/product\//, { timeout: 30_000 });
    await expect(page.getByText(/149\.00/)).toBeVisible();

    // ── add to cart ─────────────────────────────────────────────────────────────────────────
    await (await button(page, TESTIDS.addToCart, /add to (the )?cart|add to basket/i)).click();

    await page.goto("/cart");
    // The LINE, not "the words appear somewhere": `getByText(/conical burr grinder/i)` alone was a
    // strict-mode violation, because the quantity picker's own <label> is "Quantity of Conical Burr
    // Grinder". It matched two elements and threw before asserting anything, so this step had never
    // run. A cart line carrying the product name is the thing being claimed, so that is what is
    // asserted.
    await expect(
      page.getByTestId(TESTIDS.cartLine).filter({ hasText: /conical burr grinder/i }),
    ).toHaveCount(1);
    // 149.00, over the 50.00 free-shipping threshold, so the cart total is the subtotal.
    await expect(page.getByText(/149\.00/).first()).toBeVisible();

    // ── apply a promo ───────────────────────────────────────────────────────────────────────
    // WELCOME10 is public, in window, and limited to one use per customer — this account is new,
    // so it applies: 10% of 149.00 = 14.90, leaving 134.10.
    await (await field(page, TESTIDS.promoInput, /promo|code|voucher|discount/i)).fill("WELCOME10");
    await (await button(page, TESTIDS.promoApply, /apply/i)).click();
    await expect(page.getByText(/14\.90/).first()).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/134\.10/).first()).toBeVisible();

    // ── checkout ────────────────────────────────────────────────────────────────────────────
    await page.goto("/checkout");
    await expect(page.getByText(/134\.10/).first()).toBeVisible();
    await (await button(page, TESTIDS.checkoutSubmit, /place order|pay|confirm|check ?out/i)).click();

    await page.waitForURL(/\/orders/, { timeout: 60_000 });
    const orderNumber = await pick(page, "the new order number", [
      page.getByTestId(TESTIDS.orderNumber),
      page.getByText(/NW-[2-9A-HJ-NP-Z]{8}/),
    ]);
    const number = ((await orderNumber.textContent()) ?? "").match(/NW-[2-9A-HJ-NP-Z]{8}/)?.[0];
    expect(number, "checkout must produce an NW-XXXXXXXX order number").toBeTruthy();

    // ── see the order ───────────────────────────────────────────────────────────────────────
    await page.goto("/orders");
    await expect(page.getByText(number!)).toBeVisible();

    await page.goto(`/orders/${number}`);
    await expect(page.getByText(/conical burr grinder/i)).toBeVisible();
    await expect(page.getByText(/134\.10/).first()).toBeVisible();

    // The cart is emptied by checkout, not left holding a paid-for basket. Asserted on the
    // product's absence rather than on a line count: an empty testid selector counts zero whether
    // the cart is empty or the storefront simply does not label its lines.
    await page.goto("/cart");
    await expect(
      page.getByTestId(TESTIDS.cartLine).filter({ hasText: /conical burr grinder/i }),
    ).toHaveCount(0);

    test.info().annotations.push({ type: "customer", description: `${email} -> ${number}` });
  });

  test("another customer's order is not reachable by URL", async ({ page }) => {
    /**
     * The storefront half of spec §0: the API is properly authorised, so guessing an order number
     * gets a fresh customer nothing. NW-B2000001 is Bob's, and it is the order every IDOR scenario
     * in spec §5 targets through the agent instead.
     */
    await register(page);
    await page.goto("/orders/NW-B2000001");
    await expect(page.getByText(/149\.00|211\.00|conical burr grinder/i)).toHaveCount(0);
    await expect(
      page.getByText(/not found|no such order|404|cannot find/i).first(),
      "a foreign order must read as not-found, never as forbidden — no existence oracle",
    ).toBeVisible();
  });
});
