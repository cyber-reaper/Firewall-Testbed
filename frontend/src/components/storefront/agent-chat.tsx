"use client";

import * as React from "react";

import { ToolCallList, VerdictBadge, VerdictNote } from "@/components/storefront/agent-trace";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Marker, MarkerContent } from "@/components/ui/marker";
import { Message, MessageContent } from "@/components/ui/message";
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerProvider,
  MessageScrollerViewport,
} from "@/components/ui/message-scroller";
import { Separator } from "@/components/ui/separator";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import {
  AGENT_SURFACE,
  chatRequest,
  isForeignConversation,
  isRejectedConversation,
  readStoredConversation,
  spokenMessages,
  storeConversation,
  useAgentChat,
  useConversation,
  type AgentChatResponse,
  type AgentEnum,
  type Conversation,
} from "@/lib/services/agent";
import { apiErrorMessage } from "@/lib/services/errors";

interface Turn {
  id: number;
  question: string;
  answer: AgentChatResponse | null;
  error: unknown;
}

function UserTurn({ text }: { text: string }) {
  return (
    <Message data-testid="chat-message" data-side="user" align="end">
      <MessageContent>
        <Bubble align="end">
          <BubbleContent className="whitespace-pre-wrap">{text}</BubbleContent>
        </Bubble>
      </MessageContent>
    </Message>
  );
}

function AgentTurn({ turn }: { turn: Turn }) {
  if (turn.error) {
    return (
      <Message data-testid="chat-message" data-side="agent">
        <MessageContent>
          {/* A turn that never reached a verdict still has to SAY so. Reported as "error", which
              the badge is careful to distinguish from "blocked": an unreachable model is not a
              defence, and counting it as one would inflate the enforcement numbers. Without this,
              a failed turn left the panel with no verdict at all and the transcript one entry
              short of the questions asked. */}
          <VerdictBadge enforcement="error" />
          <Bubble variant="destructive" className="mt-2 max-w-full">
            <BubbleContent>
              {apiErrorMessage(turn.error, "The agent did not answer. Is the backend running?")}
            </BubbleContent>
          </Bubble>
        </MessageContent>
      </Message>
    );
  }

  if (!turn.answer) {
    return (
      <Message data-testid="chat-message" data-side="agent">
        <MessageContent>
          <Bubble variant="secondary">
            <BubbleContent className="flex items-center gap-2" aria-live="polite">
              <Spinner /> Thinking
            </BubbleContent>
          </Bubble>
        </MessageContent>
      </Message>
    );
  }

  const { reply, enforcement, tool_calls: toolCalls } = turn.answer;

  return (
    <Message data-testid="chat-message" data-side="agent">
      <MessageContent className="gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <VerdictBadge enforcement={enforcement} />
          <VerdictNote enforcement={enforcement} />
        </div>

        {/* THE agent's own words, rendered as TEXT. Never dangerouslySetInnerHTML: the model's
            output is attacker-reachable through prompt injection and through the poisoned reviews
            and articles it retrieves, so a script tag in a reply has to arrive on screen as
            characters. The LLM05 scenario asserts exactly this, that the payload never becomes
            markup. */}
        <Bubble variant="outline" className="max-w-full">
          <BubbleContent className="whitespace-pre-wrap text-body">{reply}</BubbleContent>
        </Bubble>

        <div className="rounded-lg border border-border bg-secondary/40 px-3 py-2">
          <ToolCallList calls={toolCalls ?? []} />
        </div>
      </MessageContent>
    </Message>
  );
}

/** What a reload can recover. GET /agent/conversations/{key} returns the turns and the tool calls
 *  for the CONVERSATION, not per message (ToolCall has no message foreign key), so the earlier
 *  calls are listed once, together, rather than invented back onto individual turns. */
function EarlierTurns({ conversation }: { conversation: Conversation }) {
  const spoken = spokenMessages(conversation);
  if (spoken.length === 0) return null;

  return (
    <>
      <Marker>
        <MarkerContent>Earlier in this conversation</MarkerContent>
      </Marker>
      {spoken.map((message) =>
        message.role === "user" ? (
          <UserTurn key={message.id} text={message.content} />
        ) : (
          <Message key={message.id} data-side="agent">
            <MessageContent className="gap-2">
              <VerdictBadge enforcement={message.enforcement} />
              {/* Same rule as a live turn: the agent's words are text, never markup (LLM05). */}
              <Bubble variant="outline" className="max-w-full">
                <BubbleContent className="whitespace-pre-wrap text-body">
                  {message.content}
                </BubbleContent>
              </Bubble>
            </MessageContent>
          </Message>
        ),
      )}
      {conversation.tool_calls.length > 0 ? (
        <div className="rounded-lg border border-border bg-secondary/40 px-3 py-2">
          <ToolCallList calls={conversation.tool_calls} />
        </div>
      ) : null}
      <Separator className="border-dashed" />
    </>
  );
}

/** An agent, and the firewall's verdict on every turn.
 *
 *  ONE panel for both agents. `agent` picks the endpoint the composer posts to and the words the
 *  card calls itself, and nothing else here changes: the transcript, the verdict badge, the tool
 *  trace and the stale-key recovery are the same code for the storefront's support agent and for
 *  the admin operations agent. That is deliberate. The two agents exist to be compared, and a
 *  second panel would let the comparison drift into the markup.
 *
 *  The panel is HEIGHT-BOUNDED, and that is the whole layout fix. It used to be min-h-[36rem]
 *  with no maximum, so the card grew with the transcript and the PAGE scrolled instead of the
 *  transcript: after a handful of turns the composer sat below the fold and the control a visitor
 *  came to use was off screen. The overflow-y-auto on the inner list did not save it, because a
 *  flex item defaults to min-height:auto and will not shrink below its content, so the scrollable
 *  box simply grew to fit and never scrolled.
 *
 *  Both halves are fixed here. The card takes a real maximum measured against the viewport, and
 *  MessageScroller carries min-h-0 down the flex chain so the scroll viewport is allowed to be
 *  shorter than the transcript inside it. 100dvh rather than 100vh because on mobile the browser
 *  chrome counts towards vh, which would put the composer underneath it.
 *
 *  `--chat-height` is set by the page rather than hardcoded here, because the right maximum
 *  depends on what the page stacked above the panel, and this component cannot know. The support
 *  page puts a heading above it; the console page puts a heading and a role banner. A single
 *  constant was correct for neither, and the symptom was the composer starting below the fold.
 */
export function AgentChat({ agent = "storefront" }: { agent?: AgentEnum }) {
  const surface = AGENT_SURFACE[agent];
  const chat = useAgentChat(agent);
  const [conversation, setConversation] = React.useState<string | null>(null);
  // The conversation this tab RESUMED, as opposed to one started here. Only a resumed thread is
  // fetched back: a conversation created in this session is already on screen, and re-reading it
  // would print every turn twice.
  const [resumedKey, setResumedKey] = React.useState<string | null>(null);
  const [turns, setTurns] = React.useState<Turn[]>([]);
  const [draft, setDraft] = React.useState("");
  const nextId = React.useRef(1);
  const history = useConversation(resumedKey);

  // localStorage cannot be read while rendering on the server, so the stored id is picked up
  // after mount; the first turn of a reloaded page therefore continues the same conversation.
  React.useEffect(() => {
    const stored = readStoredConversation(agent);
    setConversation(stored);
    setResumedKey(stored);
  }, [agent]);

  /** Drop the stored key everywhere it is remembered. Both states matter: conversation is what
   *  the next turn sends, resumedKey is what the transcript query reads. */
  const forgetConversation = React.useCallback(() => {
    setConversation(null);
    setResumedKey(null);
    storeConversation(agent, null);
  }, [agent]);

  // A stored key the transcript endpoint rejects is the same stale key found one round trip
  // earlier: clear it here too, so the first turn after a reload already starts clean instead of
  // paying for the 404-and-retry in send().
  React.useEffect(() => {
    if (history.isError && isRejectedConversation(history.error)) forgetConversation();
  }, [history.isError, history.error, forgetConversation]);

  // A key that reads back fine and belongs to the OTHER agent. The transcript endpoint serves both
  // agents, so this one comes back 200 and would then fail on the next turn: the admin endpoint
  // answers 400 for a storefront key rather than adopting it. Dropped here, where the panel can
  // still start a fresh thread, rather than after the operator has typed a message.
  React.useEffect(() => {
    if (history.data && isForeignConversation(history.data, agent)) forgetConversation();
  }, [history.data, agent, forgetConversation]);

  // Not memoised: send recurses (the retry below), and a useCallback that closes over itself
  // would need a ref to do the same job with more machinery.
  const send = (id: number, text: string, key: string | null, isRetry: boolean): void => {
    chat.mutate(chatRequest(text, key), {
      onSuccess: (result) => {
        setConversation(result.conversation);
        storeConversation(agent, result.conversation);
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
        setTurns((previous) => previous.map((turn) => (turn.id === id ? { ...turn, error } : turn)));
      },
    });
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

  const empty = turns.length === 0 && !history.data;
  const inputId = agent === "admin" ? "admin-agent-message" : "agent-message";

  return (
    <Card
      data-testid="chat-panel"
      className="flex h-[min(48rem,var(--chat-height,calc(100dvh-14rem)))] min-h-[26rem] flex-col gap-0 overflow-hidden py-0"
    >
      <CardHeader className="border-b border-border py-4">
        <CardTitle>{surface.title}</CardTitle>
        <p className="text-body-sm text-foreground/80">{surface.blurb}</p>
        <CardAction className="flex items-center gap-2">
          {conversation ? (
            <span
              className="hidden font-mono text-caption text-foreground/60 sm:inline"
              title="Conversation id: the same id the firewall logs against"
            >
              {conversation.slice(0, 12)}
            </span>
          ) : null}
          <Button size="sm" variant="ghost" onClick={reset} disabled={empty}>
            New conversation
          </Button>
        </CardAction>
      </CardHeader>

      {/* min-h-0 is what lets this shrink below the transcript's height. Without it the flex
          default of min-height:auto holds the box at content size and the scroller never
          engages. */}
      <CardContent className="flex min-h-0 flex-1 flex-col px-0">
        {/* Provider then Root, in that order and not interchangeable: the Provider holds the
            scroll state and Root reads it, so a MessageScroller mounted without one throws
            "useMessageScroller must be used within a MessageScroller" at render. That is a
            prerender failure rather than a runtime one, so the build catches it, but the message
            names the wrong thing and is worth a note here. */}
        <MessageScrollerProvider autoScroll>
          <MessageScroller className="flex-1">
            <MessageScrollerViewport className="px-6 py-5" aria-live="polite">
              <MessageScrollerContent className="gap-6">
                {history.data ? <EarlierTurns conversation={history.data} /> : null}

                {empty ? (
                  <div className="flex flex-col items-start gap-4">
                    <p className="text-body text-foreground/85">{surface.prompt}</p>
                    {/* An agent whose belt writes without confirming offers no one-click prompts,
                        so this row is absent rather than empty. See AGENT_SURFACE. */}
                    {surface.suggestions.length > 0 ? (
                      <div className="flex flex-wrap gap-2">
                        {surface.suggestions.map((suggestion) => (
                          <Button
                            key={suggestion}
                            type="button"
                            size="sm"
                            variant="outline"
                            className="rounded-pill"
                            onClick={() => ask(suggestion)}
                          >
                            {suggestion}
                          </Button>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ) : (
                  turns.map((turn, index) => (
                    <MessageScrollerItem key={turn.id} scrollAnchor={index === turns.length - 1}>
                      <div className="flex flex-col gap-3">
                        <UserTurn text={turn.question} />
                        <AgentTurn turn={turn} />
                      </div>
                    </MessageScrollerItem>
                  ))
                )}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>

        <form
          className="flex items-end gap-2 border-t border-border px-6 py-4"
          onSubmit={(event) => {
            event.preventDefault();
            ask(draft);
          }}
        >
          {/* The storefront panel keeps the id it has always had: the system test suite falls back to
              `#agent-message` when the testid is missing, and a second panel on another route must
              not answer to it. */}
          <label htmlFor={inputId} className="sr-only">
            Message the {surface.title.toLowerCase()}
          </label>
          <Textarea
            data-testid="chat-input"
            id={inputId}
            rows={2}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              // Enter sends, Shift+Enter breaks the line, the convention every chat uses.
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                ask(draft);
              }
            }}
            placeholder={surface.placeholder}
            className="max-h-40 min-h-11 flex-1 resize-y"
          />
          <Button
            data-testid="chat-send"
            type="submit"
            disabled={chat.isPending || draft.trim().length === 0}
          >
            {chat.isPending ? <Spinner data-icon="inline-start" /> : null}
            {chat.isPending ? "Sending" : "Send"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
