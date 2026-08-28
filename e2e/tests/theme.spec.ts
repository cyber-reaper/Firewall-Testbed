/**
 * The dark-theme toggle and the script that stops it flashing (spec §6).
 *
 * The pre-paint script is inlined into <head> at BUILD time from a constant, and it is the kind of
 * thing that fails without any symptom a human notices in passing: it reads the wrong storage key,
 * finds nothing, falls back to the OS preference, and the visitor's real choice only lands when
 * React hydrates. The first assertion pins the key by name, because "the toggle works" is true in
 * both the fixed and the broken version and would not have caught it.
 */

import { expect, test } from "@playwright/test";

const THEME_STORAGE_KEY = "northwind-theme";

test.describe("theme", () => {
  test("the pre-paint script reads the real storage key and honours a stored choice", async ({
    page,
  }) => {
    await page.goto("/");
    expect(
      await page.content(),
      "the pre-paint script must name the theme storage key — it inlined getItem(undefined) when " +
        "the constant was imported out of a client module into this server component",
    ).toContain(`localStorage.getItem("${THEME_STORAGE_KEY}")`);

    await page.evaluate(
      (storageKey) => window.localStorage.setItem(storageKey, "dark"),
      THEME_STORAGE_KEY,
    );
    await page.reload();

    await expect(page.locator("html")).toHaveClass(/dark/);
  });

  test("the toggle switches the theme and remembers it", async ({ page }) => {
    await page.goto("/");
    await page.evaluate(
      (storageKey) => window.localStorage.setItem(storageKey, "light"),
      THEME_STORAGE_KEY,
    );
    await page.reload();
    await expect(page.locator("html")).not.toHaveClass(/dark/);

    await page.getByRole("button", { name: /theme|dark|light/i }).first().click();
    await expect(page.locator("html")).toHaveClass(/dark/);

    await page.reload();
    await expect(
      page.locator("html"),
      "the choice must survive a reload, before paint",
    ).toHaveClass(/dark/);
  });
});
