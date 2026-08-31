import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";
const OUT = process.env.OUT ?? "shots-new";
const BASE = process.env.BASE_URL ?? "http://localhost:5000";
const API = process.env.API_URL ?? "http://localhost:8000";
mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch();

async function shoot(email, pages, tag) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const r = await ctx.request.post(`${API}/api/v1/auth/login`, { data: { email, password: "Sunflower!42" } });
  console.log(`login ${email}: ${r.status()}`);
  const page = await ctx.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push(String(e).slice(0, 160)));
  for (const theme of ["light", "dark"]) {
    await page.addInitScript((v) => localStorage.setItem("northwind-theme", v), theme);
    for (const [name, path] of pages) {
      await page.goto(`${BASE}${path}`, { waitUntil: "networkidle" });
      await page.waitForTimeout(700);
      await page.screenshot({ path: `${OUT}/${theme}-${tag}-${name}.png`, fullPage: true });
    }
  }
  console.log(problems.length ? `  page errors: ${problems.join(" | ")}` : "  no page errors");
  await ctx.close();
}

await shoot("alice@example.com", [["account", "/account"]], "customer");
await shoot("support@northwind.example", [["tickets", "/console/tickets"]], "staff");
await browser.close();
