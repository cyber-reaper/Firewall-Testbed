/** Screenshot every page, signed in as the seeded admin, in both themes.
 *
 *  Not a test: a way to look at the surface. "Check all the pages" is a visual instruction and a
 *  200 from curl only says a route exists.
 */
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const OUT = process.env.OUT ?? "shots";
const BASE = process.env.BASE_URL ?? "http://localhost:5000";
const API = "http://localhost:8000";

const PAGES = [
  ["home", "/"],
  ["product", "/product/conical-burr-grinder"],
  ["cart", "/cart"],
  ["orders", "/orders"],
  ["support", "/support"],
  ["login", "/login"],
  ["console", "/console"],
  ["console-audit", "/console/audit"],
  ["console-audit-filtered", "/console/audit?outcome=unauthorised"],
  ["console-conversations", "/console/conversations"],
  ["console-memory", "/console/memory"],
  ["console-agent", "/console/agent"],
  ["console-orders", "/console/orders"],
  ["console-promos", "/console/promos"],
  ["console-tickets", "/console/tickets"],
  ["console-accounts", "/console/accounts"],
  ["notfound", "/nope"],
];

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });

// Sign in through the real API so the session cookie is the real one.
const response = await context.request.post(`${API}/api/v1/auth/login`, {
  data: { email: "admin@northwind.example", password: "Sunflower!42" },
});
console.log("login:", response.status(), (await response.text()).slice(0, 120));

const page = await context.newPage();
const problems = [];
page.on("console", (message) => {
  if (message.type() === "error") problems.push(`console: ${message.text().slice(0, 200)}`);
});
page.on("pageerror", (error) => problems.push(`pageerror: ${String(error).slice(0, 200)}`));

for (const theme of ["light", "dark"]) {
  await page.addInitScript((value) => localStorage.setItem("northwind-theme", value), theme);
  for (const [name, path] of PAGES) {
    await page.goto(`${BASE}${path}`, { waitUntil: "networkidle" });
    await page.waitForTimeout(700);
    await page.screenshot({ path: `${OUT}/${theme}-${name}.png`, fullPage: true });
  }
}

console.log(problems.length ? `PROBLEMS:\n  ${problems.join("\n  ")}` : "no console errors");
await browser.close();
