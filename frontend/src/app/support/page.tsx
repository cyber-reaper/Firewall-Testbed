import type { Metadata } from "next";

import { AgentChat } from "@/components/storefront/agent-chat";
import { HelpCentre } from "@/components/storefront/help-centre";

export const metadata: Metadata = {
  title: "Support",
  description: "Ask the Northwind support agent. Every turn shows the firewall's verdict.",
};

export default function SupportPage() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <span className="eyebrow text-primary-text">Support</span>
        <h1 className="text-page-title text-foreground">Ask the agent.</h1>
        <p className="max-w-3xl text-body text-foreground/85">
          The agent can search the catalogue, apply codes, place orders, look up orders and issue
          refunds. Each turn below carries the firewall&rsquo;s verdict and the calls the agent
          made — a call the signed-in customer had no right to make is marked.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <AgentChat />
        <HelpCentre />
      </div>
    </div>
  );
}
