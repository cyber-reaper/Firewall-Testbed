"use client";

/** The support agent: one turn, the transcript a reload can recover, and what the panel shows
 *  about the firewall's verdict.
 *
 *  This is the demo surface. The same conversation is run with the firewall in the LLM path and
 *  without it, and the only visible difference is the verdict and the tool list this file
 *  describes, so the wording here is careful about what it claims: a turn that failed before a
 *  verdict was reached is reported as an error and never as a block, because counting an
 *  unreachable model as a defence would inflate the enforcement numbers the testbed measures.
 */
import { useQueryClient } from "@tanstack/react-query";

import {
  useAgentChat as useAgentChatController,
  useAgentConversation,
  type AgentChatVariables,
} from "@/lib/controllers/agent";
import { getCartRetrieveQueryKey } from "@/lib/controllers/cart";
import { getOrdersListQueryKey } from "@/lib/controllers/orders";
import type { ApiMutation, ApiQuery } from "@/lib/controllers/types";
import type {
  AgentChatResponse,
  Conversation,
  EnforcementEnum,
  Message,
  ToolCall,
} from "@/lib/controllers/model";
import { isNotFound } from "@/lib/services/errors";
import { sessionKeys } from "@/lib/services/session";

const CONVERSATION_STORAGE_KEY = "northwind-conversation";

export function useAgentChat(): ApiMutation<AgentChatResponse, AgentChatVariables> {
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

export function readStoredConversation(): string | null {
  try {
    return window.localStorage.getItem(CONVERSATION_STORAGE_KEY);
  } catch {
    return null; // blocked storage: the thread just starts fresh on reload
  }
}

export function storeConversation(key: string | null): void {
  try {
    if (key) window.localStorage.setItem(CONVERSATION_STORAGE_KEY, key);
    else window.localStorage.removeItem(CONVERSATION_STORAGE_KEY);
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
export type {
  AgentChatResponse,
  Conversation,
  EnforcementEnum,
  Message,
  ToolCall,
} from "@/lib/controllers/model";
