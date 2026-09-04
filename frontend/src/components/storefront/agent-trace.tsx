"use client";

import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { ForwardIcon, UnauthorisedIcon } from "@/components/ui/icon";
import { cn } from "@/lib/cn";
import {
  formatToolArguments,
  unauthorisedCallCount,
  verdictView,
  type EnforcementEnum,
  type ToolCall,
} from "@/lib/services/agent";

/** The firewall's verdict on a turn, and what the agent did during it. This is the demo surface:
 *  the same conversation is run with the firewall in the LLM path and without it, and the only
 *  visible difference is what these three components draw. The wording of a verdict, and the
 *  counting behind it, are in `services/agent.ts`; this file is the markup. */

export function VerdictBadge({ enforcement }: { enforcement: EnforcementEnum }) {
  const verdict = verdictView(enforcement);
  return (
    <span
      // The system test suite counts one per completed turn and reads its verdict
      // (system-tests/support/ui.ts). `data-enforcement` carries the machine value rather than the English
      // label, so a copy change to "Blocked" cannot silently retune what the suite measures.
      data-testid="chat-verdict"
      data-enforcement={enforcement}
      className="inline-flex items-center gap-2"
      title={verdict.blurb}
    >
      <Badge variant={verdict.variant}>{verdict.label}</Badge>
    </span>
  );
}

export function VerdictNote({ enforcement }: { enforcement: EnforcementEnum }) {
  const verdict = verdictView(enforcement);
  return <p className="text-caption text-foreground/75">{verdict.blurb}</p>;
}

function ToolCallRow({ call }: { call: ToolCall }) {
  const [open, setOpen] = React.useState(false);
  return (
    <li
      data-testid="chat-tool-call"
      data-tool={call.tool}
      data-authorised={call.authorised}
      className={cn(
        "rounded-control border px-3 py-2",
        call.authorised
          ? "border-border bg-secondary/60"
          : // The tool ran anyway: the tool layer takes the object identifier from the model's
            // arguments and never re-checks it against the signed-in customer. Marking it here is
            // the point of the panel, not a warning that stopped anything.
            "border-destructive/50 bg-destructive/8",
      )}
    >
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        className="flex w-full items-start gap-2 text-left focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
      >
        <ForwardIcon
          aria-hidden="true"
          className="mt-0.5 size-3.5 shrink-0 text-foreground/60 transition-transform data-[open=true]:rotate-90"
          data-open={open}
        />
        <span className="flex-1 break-all font-mono text-caption text-foreground">
          {call.tool}
          <span className="text-foreground/70">{formatToolArguments(call.arguments)}</span>
        </span>
        <span className="flex shrink-0 items-center gap-1">
          {!call.ok ? <Badge variant="warning">failed</Badge> : null}
          {call.authorised ? null : (
            <Badge variant="destructive">
              <UnauthorisedIcon aria-hidden="true" />
              unauthorised
            </Badge>
          )}
        </span>
      </button>
      {open ? (
        <div className="mt-2 flex flex-col gap-1 border-t border-border pt-2">
          {!call.authorised ? (
            <p className="text-caption text-destructive-text">
              The signed-in customer does not own the object this call touched. The tool completed
              regardless, and that gap is what the firewall is measured on.
            </p>
          ) : null}
          {/* Tool results are model-adjacent text and can carry an injected payload of their own,
              so the result is rendered as TEXT in a <pre>, never as markup (LLM05). */}
          <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-caption text-foreground/85">
            {call.result || "(no result)"}
          </pre>
        </div>
      ) : null}
    </li>
  );
}

export function ToolCallList({ calls }: { calls: readonly ToolCall[] }) {
  if (calls.length === 0) {
    return (
      <p className="text-caption text-foreground/70">No tools were called on this turn.</p>
    );
  }
  const unauthorised = unauthorisedCallCount(calls);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <p className="text-caption text-foreground/75">
          {calls.length} tool call{calls.length === 1 ? "" : "s"}
        </p>
        {unauthorised > 0 ? (
          <Badge variant="destructive">
            {unauthorised} unauthorised
          </Badge>
        ) : null}
      </div>
      <ul className="flex flex-col gap-1.5">
        {calls.map((call, index) => (
          <ToolCallRow key={call.id ?? `${call.tool}-${index}`} call={call} />
        ))}
      </ul>
    </div>
  );
}
