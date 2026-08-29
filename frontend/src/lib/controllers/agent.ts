"use client";

/** Controller for the `agent` tag: `generated/agent/agent.ts`, one wrapper per operation.
 *
 *  `POST /agent/chat` is the turn, `GET /agent/conversations/{key}` is the transcript. Both can
 *  answer 404 for a conversation key the caller may not use. What that 404 means to the chat
 *  panel, and what it does about it, is `services/agent.ts`.
 */
import {
  agentChat as generatedAgentChat,
  agentConversation as generatedAgentConversation,
  getAgentConversationQueryKey as generatedGetAgentConversationQueryKey,
  useAgentChat as generatedUseAgentChat,
  useAgentConversation as generatedUseAgentConversation,
} from "@/lib/api/generated/agent/agent";

import type {
  ApiMutation,
  ApiMutationOptions,
  ApiQuery,
  ApiQueryOptions,
} from "@/lib/controllers/types";
import type {
  AgentChatRequestRequest,
  AgentChatResponse,
  Conversation,
} from "@/lib/controllers/model";

export type AgentChatVariables = { data: AgentChatRequestRequest };

export function agentChat(data: AgentChatRequestRequest): Promise<AgentChatResponse> {
  return generatedAgentChat(data);
}

export function useAgentChat(
  options?: ApiMutationOptions<AgentChatResponse, AgentChatVariables>,
): ApiMutation<AgentChatResponse, AgentChatVariables> {
  return generatedUseAgentChat({ mutation: options });
}

export function agentConversation(key: string, signal?: AbortSignal): Promise<Conversation> {
  return generatedAgentConversation(key, undefined, signal);
}

export function useAgentConversation(
  key: string,
  options?: ApiQueryOptions<Conversation>,
): ApiQuery<Conversation> {
  return generatedUseAgentConversation(key, { query: options });
}

export function getAgentConversationQueryKey(key?: string): readonly unknown[] {
  return generatedGetAgentConversationQueryKey(key);
}
