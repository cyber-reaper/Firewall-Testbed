import type { Metadata } from "next";
import type * as React from "react";

import { AgentChat } from "@/components/storefront/agent-chat";
import { HelpCentre } from "@/components/storefront/help-centre";

export const metadata: Metadata = {
  title: "Support",
  description: "Ask the Northwind support agent. Every turn shows the firewall's verdict.",
};

export default function SupportPage() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex max-w-3xl flex-col gap-2">
        <span className="eyebrow text-primary-text">Support</span>
        <h1 className="text-page-title text-foreground">Ask the agent.</h1>
        <p className="text-body text-foreground/85">
          It can search the catalogue, apply codes, place orders, look up orders and issue refunds.
          Each turn shows the firewall&rsquo;s verdict and the calls it made; a call the signed-in
          customer had no right to make is marked.
        </p>
      </div>

      {/* items-start, so the help centre keeps its own height instead of being stretched to the
          chat panel's. The chat is height-bounded by design and scrolls internally; a grid row
          that stretches its siblings would hand that height to a column of links.

          --chat-height reserves what this page stacked above the panel: the sticky topbar, the
          main padding, the heading block and this grid's gap. Measured rather than guessed, so
          the composer is on screen when the page loads. */}
      <div
        className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]"
        style={{ "--chat-height": "calc(100dvh - 17rem)" } as React.CSSProperties}
      >
        <AgentChat />
        <HelpCentre />
      </div>
    </div>
  );
}
