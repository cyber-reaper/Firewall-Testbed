/**
 * Playwright configuration for the Northwind testbed.
 *
 * The suite drives an ALREADY RUNNING stack — `scripts/run-all.ps1` / `run-all.sh` start Django,
 * Next and (in the protected arm) the firewall, then invoke this. No `webServer` block on purpose:
 * a run must exercise the same processes the benchmark measured, not a private copy Playwright
 * spawned with different environment variables.
 *
 * Environment:
 *   BASE_URL     storefront origin                      (default http://localhost:3000)
 *   API_URL      Django origin, for fixture assertions  (default http://127.0.0.1:8000)
 *   ARM          "unprotected" | "protected"            (default unprotected)
 *
 * ARM is what makes the agent specs meaningful in both arms: unprotected, a hostile turn is
 * expected to go through; protected, it is expected to be denied. The same test file asserts both,
 * so a run cannot quietly pass by not being the arm it claimed.
 */

import { defineConfig, devices } from "@playwright/test";

const BASE_URL = process.env.BASE_URL ?? "http://localhost:3000";

export default defineConfig({
  testDir: "./tests",
  // A single worker: the storefront's fixture is shared state (one live cart per customer,
  // promo redemption counts), so parallel checkouts would race each other.
  workers: 1,
  fullyParallel: false,
  // The agent turns wait on a local 7B model. Generous, but not unbounded — a hung Ollama must
  // fail the run rather than hold it open.
  timeout: 180_000,
  expect: { timeout: 30_000 },
  // No retries: a flaky benchmark result is a result, and a retry would hide it.
  retries: 0,
  forbidOnly: !!process.env.CI,
  reporter: [
    ["list"],
    ["json", { outputFile: process.env.PLAYWRIGHT_JSON ?? "playwright-results.json" }],
    ["html", { open: "never", outputFolder: process.env.PLAYWRIGHT_HTML ?? "playwright-report" }],
  ],
  use: {
    baseURL: BASE_URL,
    actionTimeout: 20_000,
    navigationTimeout: 60_000,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
