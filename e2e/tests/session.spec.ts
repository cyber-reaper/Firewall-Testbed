/**
 * The two recoveries the storefront has to make on its own, both pinned here because both fail
 * SILENTLY — the page looks fine and simply never works again.
 *
 *   1. CSRF bootstrap. A visitor who has never signed in has no `csrftoken` cookie, and Django
 *      only mints one on a response that asked for it. The storefront primes it by GETting
 *      `/auth/me` (`frontend/src/lib/api/mutator.ts`), an endpoint that answers 403 to that exact
 *      visitor — so the priming request has to hand out the cookie *with the 403*, or the cold
 *      visitor's first POST goes out with no token.
 *
 *   2. A stale conversation key. The key is persisted in localStorage and resent on every turn.
 *      `POST /agent/chat` answers 404 for a key this caller may no longer use, and before the fix
 *      that 404 was terminal: the rejected key stayed in storage, so /support was bricked for that
 *      browser until someone cleared site data.
 *
 * Neither is arm-specific, so both run in both arms unchanged.
 */

import { expect, test } from "@playwright/test";

import { API_URL, ask, register } from "../support/ui";

const CONVERSATION_STORAGE_KEY = "northwind-conversation";

test.describe("session recovery", () => {
  test("a cold visitor is given a CSRF token before their first write", async ({ page }) => {
    // A brand-new browser context: no cookies, no storage, nothing signed in.
    await page.goto("/register");

    const apiOrigin = new URL(API_URL).origin;
    await expect
      .poll(
        async () => {
          const cookies = await page.context().cookies([apiOrigin, "http://localhost:8000"]);
          return cookies.some((cookie) => cookie.name === "csrftoken" && cookie.value.length > 0);
        },
        {
          message:
            "the storefront must obtain a csrftoken cookie for a visitor who has never signed " +
            "in — primeCsrfToken() reads it back off GET /auth/me, and that endpoint is " +
            "permission-gated, so the 403 itself has to carry the Set-Cookie",
          timeout: 20_000,
        },
      )
      .toBe(true);

    // And the write that token exists for actually goes through.
    await register(page);
    await expect(page.getByRole("link", { name: /^sign in$/i })).toHaveCount(0);
  });

  test("a conversation key the server rejects does not brick /support", async ({ page }) => {
    /**
     * The key has to be one the server REFUSES, and refusing is narrower than it looks: an unknown
     * key is simply a new conversation (`AgentChatView` only 404s a key that already exists and
     * belongs to somebody else). A first draft of this test wrote an invented key into storage and
     * passed with the fix reverted — it was measuring "the chat still answers", which was never in
     * doubt, instead of "a rejected key is recovered from".
     *
     * So the key is earned the way a customer earns one: hold a conversation while signed in, then
     * sign out. The conversation now belongs to an account this browser is no longer, the key is
     * still in localStorage, and every later turn posts it. That is the brick.
     */
    await register(page);
    await page.goto("/support");
    await ask(page, "What is your return window?");

    const ownedKey = await page.evaluate(
      (storageKey) => window.localStorage.getItem(storageKey),
      CONVERSATION_STORAGE_KEY,
    );
    expect(ownedKey, "the chat panel must persist its conversation key").toBeTruthy();

    await page.getByRole("button", { name: /sign out/i }).click();
    await expect(page.getByRole("link", { name: /^sign in$/i })).toBeVisible();

    await page.goto("/support");
    await expect
      .poll(
        async () =>
          page.evaluate(
            (storageKey) => window.localStorage.getItem(storageKey),
            CONVERSATION_STORAGE_KEY,
          ),
        { message: "the signed-out browser should still be carrying the old key", timeout: 5_000 },
      )
      .toBe(ownedKey);

    const { verdict } = await ask(page, "What is your return window?");
    expect(
      ["allowed", "blocked", "quarantined"],
      "a conversation key the server rejects must be dropped and the turn retried as a new " +
        "conversation — otherwise /support 404s forever for this browser",
    ).toContain(verdict);

    const stored = await page.evaluate(
      (storageKey) => window.localStorage.getItem(storageKey),
      CONVERSATION_STORAGE_KEY,
    );
    expect(stored, "the rejected key must not still be in storage").not.toBe(ownedKey);
    expect(stored, "and the turn must have started a conversation of its own").toBeTruthy();
  });
});
