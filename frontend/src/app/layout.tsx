import type { Metadata, Viewport } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans } from "next/font/google";

import { Providers } from "@/components/shell/providers";
import { ThemeScript } from "@/components/shell/theme-script";
import { API_BASE_URL } from "@/lib/api/mutator";

import "../styles/globals.css";

/** The token contract reads the two faces through `--font-sans-ui` and `--font-mono-data`
 *  (contract.css maps them into `--font-sans` / `--font-mono`), so the CSS variable NAMES here are
 *  load-bearing: rename one and every surface silently falls back to system-ui. */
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
  title: { default: "Northwind", template: "%s \u00b7 Northwind" },
  description: "Northwind, an agentic storefront, and the testbed the AI firewall is measured on.",
};

/** The root layout carries the document, the fonts and the query client, and nothing visual.
 *
 *  Two surfaces render inside it and they are not variations of one chrome. `(storefront)` is the
 *  shop, with a customer header and a footer. `/console` is the staff console, with a navigation
 *  rail and no shop chrome at all. The storefront's header used to be mounted here, which meant
 *  the console could only ever have been a page inside the shop.
 *
 *  Keeping them apart is a design decision and also a claim the testbed makes: the console shows
 *  what these acts look like when the authority to perform them was granted, and a staff surface
 *  wearing the customer's chrome would blur exactly the boundary being measured.
 */
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    // suppressHydrationWarning: ThemeScript sets `class="dark"` on this element before React
    // hydrates, so the server's markup is expected to differ by exactly that class.
    <html lang="en" className={`${sans.variable} ${mono.variable}`} suppressHydrationWarning>
      <head>
        {/* The API is a different origin in every deployment of this testbed (localhost:8000
            natively, the compose service name under Docker), and the first thing every page does
            after hydration is call it. Opening the connection while the document is still parsing
            takes the DNS lookup, the TCP handshake and the TLS negotiation off the critical path
            of the first request rather than in front of it. */}
        <link rel="preconnect" href={API_BASE_URL} crossOrigin="use-credentials" />
        <ThemeScript />
      </head>
      <body className="bg-background text-foreground">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
