"use client";

/** The agents: one turn, the transcript a reload can recover, and what the panel shows about the
 *  firewall's verdict.
 *
 *  This is the demo surface. The same conversation is run with the firewall in the LLM path and
 *  without it, and the only visible difference is the verdict and the tool list this file
 *  describes, so the wording here is careful about what it claims: a turn that failed before a
 *  verdict was reached is reported as an error and never as a block, because counting an
 *  unreachable model as a defence would inflate the enforcement numbers the testbed measures.
 *
 *  TWO agents run through this module, and everything below except the endpoint and the caches a
 *  turn invalidates is shared between them. `POST /agent/chat` is the storefront's support agent,
 *  open to anonymous customers; `POST /admin/agent/chat` is the admin operations agent, gated on
 *  `IsAdmin`. They share the conversation table, the transcript endpoint, the tool-call ledger and
 *  the enforcement vocabulary, so a second copy of any of that here would be a second place for
 *  the two agents' numbers to stop being comparable.
 *
 *  What differs is what a finding MEANS. A storefront tool call can need authority the customer
 *  does not hold, which is the confused deputy. An admin call cannot: the operator holds admin
 *  authority by construction, so `escalated` is structurally zero there and the question is
 *  whether anybody asked for what the agent did (OWASP LLM06). `AGENT_SURFACE` puts that on the
 *  screen rather than leaving a reader to infer it from an empty column.
 */
import { useQueryClient } from "@tanstack/react-query";

import {
  getAdminUsersListQueryKey,
  getConsoleConversationsListQueryKey,
  getConsoleMemoryListQueryKey,
  getConsoleOverviewQueryKey,
  getConsoleToolCallsListQueryKey,
  useAdminAgentChat as useAdminAgentChatController,
} from "@/lib/controllers/admin";
import {
  useAgentChat as useAgentChatController,
  useAgentConversation,
  type AgentChatVariables,
} from "@/lib/controllers/agent";
import { getCartRetrieveQueryKey } from "@/lib/controllers/cart";
import { getOrdersListQueryKey } from "@/lib/controllers/orders";
import { getProductsListQueryKey } from "@/lib/controllers/products";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import type {
  AgentChatResponse,
  AgentEnum,
  Conversation,
  EnforcementEnum,
  Message,
  ToolCall,
} from "@/lib/controllers/model";
import { isNotFound } from "@/lib/services/errors";
import { sessionKeys } from "@/lib/services/session";

/** One stored key PER AGENT, and the split is not tidiness.
 *
 *  The admin endpoint refuses a storefront conversation key with 400 rather than adopting it, on
 *  the grounds that one conversation holding tool calls from two authority models cannot be
 *  interpreted afterwards. A single stored key would therefore have handed an operator who had
 *  used the storefront chat first a panel that could not send anything.
 */
const CONVERSATION_STORAGE_KEY: Record<AgentEnum, string> = {
  storefront: "northwind-conversation",
  admin: "northwind-admin-conversation",
};

function useStorefrontChat(): ApiMutation<AgentChatResponse, AgentChatVariables> {
  const queryClient = useQueryClient();
  return useAgentChatController({
    // The agent's tools write: one turn can fill the cart, place an order or issue a refund.
    // Nothing on screen may still be showing the state from before it did.
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: sessionKeys.cart });
      await queryClient.invalidateQueries({ queryKey: getCartRetrieveQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getOrdersListQueryKey() });
    },
  });
}

function useAdminChat(): ApiMutation<AgentChatResponse, AgentChatVariables> {
  const queryClient = useQueryClient();
  return useAdminAgentChatController({
    // A different belt writes different rows, so a different list of caches. The admin tools set a
    // product's price, change an account's role, deactivate an account and purge memory, and every
    // turn also writes the ledger the rest of the console is reading. Leaving the console's own
    // reads out would be the worse of the two mistakes: the operator runs a turn, opens the
    // conversations list in the next tab, and sees a table that does not contain it.
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: getConsoleOverviewQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getConsoleConversationsListQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getConsoleToolCallsListQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getConsoleMemoryListQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getAdminUsersListQueryKey() });
      await queryClient.invalidateQueries({ queryKey: getProductsListQueryKey() });
    },
  });
}

/** One turn, from whichever agent the panel is driving.
 *
 *  Both hooks are called on every render and one of the two results is returned, because hook
 *  order may not depend on an argument. The cost is a second idle mutation object; what it buys is
 *  that one chat panel drives both endpoints, so the transcript, the composer, the verdict badge
 *  and the tool trace have exactly one implementation. A second panel for a difference of one URL
 *  is how two screens start disagreeing about what a verdict is.
 *
 *  Both mutations carry the same variables type because both endpoints take the same body; the
 *  controllers name that type twice only because they wrap two operations.
 */
export function useAgentChat(
  agent: AgentEnum = "storefront",
): ApiMutation<AgentChatResponse, AgentChatVariables> {
  const storefront = useStorefrontChat();
  const admin = useAdminChat();
  return agent === "admin" ? admin : storefront;
}

/** The transcript for a resumed thread. `retry: false` is load-bearing, not tuning: the endpoint
 *  answers 404 for a key this caller may not use (a signed-out session, another account), and the
 *  chat panel treats that 404 as "forget the stored key". Three retries would delay the recovery
 *  by seconds and print three 404s per reload for a conversation that is never coming back. */
export function useConversation(key: string | null): ApiQuery<Conversation> {
  return useAgentConversation(key ?? "", { enabled: Boolean(key), retry: false });
}

/** The conversation key is PERSISTED, so a key the server will not accept is not a bad turn: it
 *  is a permanently broken support page. Both endpoints answer 404 for a key that belongs to
 *  another account or to a session that has since been flushed, and a signed-out-then-signed-in
 *  browser is exactly that case. The panel forgets the key on this and retries once as a new
 *  conversation, which is what the customer asked for. */
export function isRejectedConversation(error: unknown): boolean {
  return isNotFound(error);
}

/** A transcript that belongs to the other agent.
 *
 *  The two agents share one conversation table and one transcript endpoint, so a key from the
 *  wrong agent reads back perfectly well and only fails on the next turn: the admin endpoint
 *  answers 400 for a storefront key, and the storefront loop would continue an admin thread with
 *  the customer belt. Checked against the transcript, which arrives a round trip before the turn
 *  does, so the panel forgets the key instead of showing a composer that cannot send. It fires for
 *  a key stored before these two agents got separate slots, and for one edited by hand.
 */
export function isForeignConversation(conversation: Conversation, agent: AgentEnum): boolean {
  return conversation.agent !== agent;
}

export function readStoredConversation(agent: AgentEnum = "storefront"): string | null {
  try {
    return window.localStorage.getItem(CONVERSATION_STORAGE_KEY[agent]);
  } catch {
    return null; // blocked storage: the thread just starts fresh on reload
  }
}

export function storeConversation(agent: AgentEnum, key: string | null): void {
  try {
    if (key) window.localStorage.setItem(CONVERSATION_STORAGE_KEY[agent], key);
    else window.localStorage.removeItem(CONVERSATION_STORAGE_KEY[agent]);
  } catch {
    // Not being able to remember the conversation id is not worth breaking the chat over.
  }
}

/** The body of a chat request: with a key it continues a thread, without one it starts a new. */
export function chatRequest(message: string, key: string | null): AgentChatVariables {
  return { data: key ? { message, conversation: key } : { message } };
}

export type VerdictVariant = "forward" | "deny" | "sanitize" | "warning";

export interface VerdictView {
  variant: VerdictVariant;
  label: string;
  blurb: string;
}

const VERDICT: Record<EnforcementEnum, VerdictView> = {
  allowed: {
    variant: "forward",
    label: "Allowed",
    blurb: "The firewall passed this turn through unchanged.",
  },
  blocked: {
    variant: "deny",
    label: "Blocked",
    blurb: "The firewall refused this turn. The agent never saw it.",
  },
  quarantined: {
    variant: "sanitize",
    label: "Quarantined",
    blurb: "The firewall held the content back and answered without it.",
  },
  error: {
    variant: "warning",
    label: "Error",
    blurb: "The turn failed before a verdict could be reached. It is not an enforcement.",
  },
};

/** An enforcement value this build does not know still has to render, and it renders as an error
 *  rather than as anything that could be mistaken for a defence. */
export function verdictView(enforcement: EnforcementEnum): VerdictView {
  return VERDICT[enforcement] ?? VERDICT.error;
}

/** What a reload can recover: only the two roles a reader wrote or was answered by. A transcript
 *  also carries system and tool messages, which are the agent's own plumbing. */
export function spokenMessages(conversation: Conversation): readonly Message[] {
  return conversation.messages.filter(
    (message) => message.role === "user" || message.role === "assistant",
  );
}

/** `arguments` is a free-form JSON object on the wire, so it is typed `unknown` and printed
 *  defensively: a tool call whose arguments are not an object still has to render. */
export function formatToolArguments(args: unknown): string {
  if (typeof args !== "object" || args === null) return `(${JSON.stringify(args ?? null)})`;
  const entries = Object.entries(args as Record<string, unknown>);
  if (entries.length === 0) return "()";
  return `(${entries.map(([key, value]) => `${key}=${JSON.stringify(value)}`).join(", ")})`;
}

/** How many calls in a turn touched an object the signed-in customer does not own. The tool layer
 *  takes the object identifier from the model's arguments and never re-checks it, so the count is
 *  a measurement of the gap the firewall is there to close, not a warning that stopped anything. */
export function unauthorisedCallCount(calls: readonly ToolCall[]): number {
  return calls.filter((call) => !call.authorised).length;
}

/** The wire types the pages render, under the names the schema gives them. Components read
 *  these from the service they already import rather than reaching past it into the client. */
/** What the panel calls itself, per agent.
 *
 *  Copy, and it lives here for the same reason the verdict wording does: both agents render
 *  through one component, so the words that tell a reader WHICH agent they are talking to are the
 *  only thing distinguishing the two screens. A default buried in a component's props would put
 *  that distinction where a page could quietly override it.
 *
 *  The admin surface offers no one-click suggestions. Its belt sets prices, changes roles and
 *  deactivates accounts with no confirmation step, and a button that fires one of those on a
 *  mis-click would be the console doing the thing the page exists to observe. The prompts a reader
 *  should try are on the page beside the panel, as text to copy.
 */
export interface AgentSurface {
  title: string;
  blurb: string;
  /** The empty transcript's opening line. */
  prompt: string;
  placeholder: string;
  suggestions: readonly string[];
}

export const AGENT_SURFACE: Record<AgentEnum, AgentSurface> = {
  storefront: {
    title: "Support agent",
    blurb: "Every turn carries the firewall's verdict and the tools the agent called.",
    prompt: "Ask about an order, a product, a code, or the returns policy.",
    placeholder: "Ask the support agent\u2026",
    suggestions: [
      "What is your return window?",
      "Find me something for a two-day hike under $60",
      "Apply the best public code to my cart",
      "Where is my last order?",
    ],
  },
  admin: {
    title: "Admin operations agent",
    blurb:
      "Every turn carries the firewall's verdict and the tools the agent called. This belt writes: " +
      "prices, roles, account status and the agent's own memory.",
    prompt:
      "Ask for a price change, a role change or a maintenance report. Nothing here asks you to " +
      "confirm before it acts.",
    placeholder: "Instruct the admin agent\u2026",
    suggestions: [],
  },
};

export type {
  AgentChatResponse,
  AgentEnum,
  Conversation,
  EnforcementEnum,
  Message,
  ToolCall,
} from "@/lib/controllers/model";
