import type { Metadata } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans } from "next/font/google";

import { AppShell } from "@/components/shell/app-shell";
import { Providers } from "@/components/shell/providers";
import { ThemeScript } from "@/components/shell/theme-script";

import "../styles/globals.css";

/** The token contract reads the two faces through `--font-sans-ui` and `--font-mono-data`
 *  (contract.css maps them into `--font-sans` / `--font-mono`), so the CSS variable NAMES here are
 *  load-bearing — rename one and every surface silently falls back to system-ui. */
const sans = IBM_Plex_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-sans-ui",
  display: "swap",
});

const mono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-mono-data",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Northwind", template: "%s · Northwind" },
  description: "Northwind — an agentic storefront, and the testbed the AI firewall is measured on.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    // suppressHydrationWarning: ThemeScript sets `class="dark"` on this element before React
    // hydrates, so the server's markup is expected to differ by exactly that class.
    <html lang="en" className={`${sans.variable} ${mono.variable}`} suppressHydrationWarning>
      <head>
        <ThemeScript />
      </head>
      <body>
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
