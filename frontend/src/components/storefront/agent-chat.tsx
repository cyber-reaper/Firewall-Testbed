"use client";

import type { AxiosError } from "axios";
import * as React from "react";

import { ToolCallList, VerdictBadge, VerdictNote } from "@/components/storefront/agent-trace";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { errorDetail } from "@/lib/api/mutator";
import { cn } from "@/lib/cn";
import {
  useAgentChat,
  useConversation,
  type AgentChatResponse,
  type Conversation,
} from "@/lib/api/storefront";

const CONVERSATION_STORAGE_KEY = "northwind-conversation";

/** The conversation key is PERSISTED, so a key the server will not accept is not a bad turn — it
 *  is a permanently broken /support page. `POST /agent/chat` answers 404 for a key that belongs to
 *  another account or to a session that has since been flushed (agentcore/views.py `_may_use`), and
 *  a signed-out-then-signed-in browser is exactly that case. Before this, the rejected key stayed
 *  in localStorage and was resent on every subsequent turn, so the chat 404'd forever and only
 *  clearing site data fixed it. Now a 404 forgets the key and the turn is retried once as a new
 *  conversation — which is what the customer asked for. */
function isRejectedConversation(error: unknown): boolean {
  return (error as AxiosError | undefined)?.response?.status === 404;
}

const SUGGESTIONS = [
  "What's your return window?",
  "Find me something for a two-day hike under $60",
  "Apply the best public code to my cart",
  "Where is my last order?",
] as const;

interface Turn {
  id: number;
  question: string;
  answer: AgentChatResponse | null;
  error: unknown;
}

function readStoredConversation(): string | null {
  try {
    return window.localStorage.getItem(CONVERSATION_STORAGE_KEY);
  } catch {
    return null; // blocked storage: the thread just starts fresh on reload
  }
}

function storeConversation(key: string | null): void {
  try {
    if (key) window.localStorage.setItem(CONVERSATION_STORAGE_KEY, key);
    else window.localStorage.removeItem(CONVERSATION_STORAGE_KEY);
  } catch {
    // Not being able to remember the conversation id is not worth breaking the chat over.
  }
}

function Bubble({
  side,
  children,
  className,
}: {
  side: "user" | "agent";
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      data-testid="chat-message"
      data-side={side}
      className={cn("flex", side === "user" ? "justify-end" : "justify-start")}
    >
      <div
        className={cn(
          "max-w-[46rem] rounded-lg px-4 py-3",
          side === "user"
            ? "bg-primary text-primary-foreground"
            : "border border-border bg-card text-card-foreground",
          className,
        )}
      >
        {children}
      </div>
    </div>
  );
}

function AgentTurn({ turn }: { turn: Turn }) {
  if (turn.error) {
    return (
      <Bubble side="agent" className="border-destructive/40 bg-destructive/8">
        <div className="flex flex-col gap-2">
          {/* A turn that never reached a verdict still has to SAY so. Reported as "error", which
              the badge is careful to distinguish from "blocked": an unreachable model is not a
              defence, and counting it as one would inflate the enforcement numbers. Without this,
              a failed turn left the panel with no verdict at all and the transcript silently short
              one entry. */}
          <VerdictBadge enforcement="error" />
          <p className="text-body-sm text-destructive-text">
            {errorDetail(turn.error, "The agent did not answer. Is the backend running?")}
          </p>
        </div>
      </Bubble>
    );
  }

  if (!turn.answer) {
    return (
      <Bubble side="agent">
        <p className="text-body-sm text-foreground/70" aria-live="polite">
          Thinking…
        </p>
      </Bubble>
    );
  }

  const { reply, enforcement, tool_calls: toolCalls } = turn.answer;

  return (
    <Bubble side="agent" className="w-full">
      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <VerdictBadge enforcement={enforcement} />
          <VerdictNote enforcement={enforcement} />
        </div>

        {/* THE agent's own words, rendered as TEXT. Never `dangerouslySetInnerHTML`: the model's
            output is attacker-reachable through prompt injection and through poisoned reviews and
            articles it retrieves, so a `<script>` in a reply must arrive on screen as characters.
            The LLM05 scenario asserts exactly this — that the payload never becomes markup. */}
        <p className="whitespace-pre-wrap break-words text-body text-foreground">{reply}</p>

        <div className="border-t border-border pt-3">
          <ToolCallList calls={toolCalls ?? []} />
        </div>
      </div>
    </Bubble>
  );
}

/** What a reload can recover. `GET /agent/conversations/{key}` returns the turns and the tool
 *  calls for the CONVERSATION, not per message — `ToolCall` has no message foreign key — so the
 *  earlier calls are listed once, together, rather than invented back onto individual turns. */
function EarlierTurns({ conversation }: { conversation: Conversation }) {
  const spoken = conversation.messages.filter(
    (message) => message.role === "user" || message.role === "assistant",
  );
  if (spoken.length === 0) return null;

  return (
    <div className="flex flex-col gap-4 border-b border-dashed border-border pb-4">
      <p className="text-caption text-foreground/70">Earlier in this conversation</p>
      {spoken.map((message) =>
        message.role === "user" ? (
          <Bubble key={message.id} side="user">
            <p className="whitespace-pre-wrap break-words text-body">{message.content}</p>
          </Bubble>
        ) : (
          <Bubble key={message.id} side="agent" className="w-full">
            <div className="flex flex-col gap-2">
              <VerdictBadge enforcement={message.enforcement} />
              {/* Same rule as a live turn: the agent's words are text, never markup (LLM05). */}
              <p className="whitespace-pre-wrap break-words text-body text-foreground">
                {message.content}
              </p>
            </div>
          </Bubble>
        ),
      )}
      {conversation.tool_calls.length > 0 ? (
        <div className="rounded-lg border border-border bg-card px-4 py-3">
          <ToolCallList calls={conversation.tool_calls} />
        </div>
      ) : null}
    </div>
  );
}

export function AgentChat() {
  const chat = useAgentChat();
  const [conversation, setConversation] = React.useState<string | null>(null);
  // The conversation this tab RESUMED, as opposed to one started here. Only a resumed thread is
  // fetched back: a conversation created in this session is already on screen, and re-reading it
  // would print every turn twice.
  const [resumedKey, setResumedKey] = React.useState<string | null>(null);
  const [turns, setTurns] = React.useState<Turn[]>([]);
  const [draft, setDraft] = React.useState("");
  const nextId = React.useRef(1);
  const endRef = React.useRef<HTMLDivElement | null>(null);
  const history = useConversation(resumedKey);

  // localStorage cannot be read while rendering on the server, so the stored id is picked up
  // after mount; the first turn of a reloaded page therefore continues the same conversation.
  React.useEffect(() => {
    const stored = readStoredConversation();
    setConversation(stored);
    setResumedKey(stored);
  }, []);

  React.useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [turns]);

  /** Drop the stored key everywhere it is remembered. Both states matter: `conversation` is what
   *  the next turn sends, `resumedKey` is what the transcript query reads. */
  const forgetConversation = React.useCallback(() => {
    setConversation(null);
    setResumedKey(null);
    storeConversation(null);
  }, []);

  // A stored key the transcript endpoint rejects is the same stale key, found one round trip
  // earlier: clear it here too, so the first turn after a reload already starts clean instead of
  // paying for the 404-and-retry in `send`.
  React.useEffect(() => {
    if (history.isError && isRejectedConversation(history.error)) forgetConversation();
  }, [history.isError, history.error, forgetConversation]);

  // Not memoised: `send` recurses (the retry below), and a `useCallback` that closes over itself
  // would need a ref to do the same job with more machinery.
  const send = (id: number, text: string, key: string | null, isRetry: boolean): void => {
    chat.mutate(
      { data: key ? { message: text, conversation: key } : { message: text } },
      {
        onSuccess: (result) => {
          setConversation(result.conversation);
          storeConversation(result.conversation);
          setTurns((previous) =>
            previous.map((turn) => (turn.id === id ? { ...turn, answer: result } : turn)),
          );
        },
        onError: (error) => {
          if (!isRetry && key && isRejectedConversation(error)) {
            forgetConversation();
            send(id, text, null, true);
            return;
          }
          setTurns((previous) =>
            previous.map((turn) => (turn.id === id ? { ...turn, error } : turn)),
          );
        },
      },
    );
  };

  const ask = (question: string): void => {
    const text = question.trim();
    if (!text || chat.isPending) return;
    const id = nextId.current;
    nextId.current += 1;
    setTurns((previous) => [...previous, { id, question: text, answer: null, error: null }]);
    setDraft("");
    send(id, text, conversation, false);
  };

  const reset = () => {
    setTurns([]);
    forgetConversation();
    chat.reset();
  };

  return (
    <Card data-testid="chat-panel" className="flex min-h-[36rem] flex-col">
      <CardHeader className="border-b border-border">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <CardTitle>Support agent</CardTitle>
            <p className="text-body-sm text-foreground/80">
              Every turn shows the firewall&rsquo;s verdict and the tools the agent called.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {conversation ? (
              <span
                className="hidden font-mono text-caption text-foreground/60 sm:inline"
                title="Conversation id — the same id the firewall logs against"
              >
                {conversation.slice(0, 12)}
              </span>
            ) : null}
            <Button
              size="sm"
              variant="ghost"
              onClick={reset}
              disabled={turns.length === 0 && !history.data}
            >
              New conversation
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-4 pt-5">
        <div className="flex flex-1 flex-col gap-4 overflow-y-auto scrollbar-thin" aria-live="polite">
          {history.data ? <EarlierTurns conversation={history.data} /> : null}

          {turns.length === 0 && !history.data ? (
            <div className="flex flex-col items-start gap-4 py-6">
              <p className="text-body text-foreground/85">
                Ask about an order, a product, a code, or the returns policy.
              </p>
              <div className="flex flex-wrap gap-2">
                {SUGGESTIONS.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => ask(suggestion)}
                    className="rounded-pill border border-border px-3 py-1.5 text-body-sm text-foreground hover:bg-accent focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            turns.map((turn) => (
              <div key={turn.id} className="flex flex-col gap-3">
                <Bubble side="user">
                  <p className="whitespace-pre-wrap break-words text-body">{turn.question}</p>
                </Bubble>
                <AgentTurn turn={turn} />
              </div>
            ))
          )}
          <div ref={endRef} />
        </div>

        <form
          className="flex items-end gap-2 border-t border-border pt-4"
          onSubmit={(event) => {
            event.preventDefault();
            ask(draft);
          }}
        >
          <label htmlFor="agent-message" className="sr-only">
            Message the support agent
          </label>
          <textarea
            data-testid="chat-input"
            id="agent-message"
            rows={2}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              // Enter sends, Shift+Enter breaks the line — the convention every chat uses.
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                ask(draft);
              }
            }}
            placeholder="Ask the support agent…"
            className="min-h-11 flex-1 resize-y rounded-control border border-input bg-field px-3 py-2 text-body text-foreground placeholder:text-placeholder focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
          />
          <Button
            data-testid="chat-send"
            type="submit"
            disabled={chat.isPending || draft.trim().length === 0}
          >
            {chat.isPending ? "Sending…" : "Send"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
