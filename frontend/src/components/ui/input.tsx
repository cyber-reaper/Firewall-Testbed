import * as React from "react";

import { cn } from "@/lib/cn";

export type InputProps = React.InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean };

export const Input = React.forwardRef<HTMLInputElement, InputProps>(function Input(
  { className, invalid = false, ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      aria-invalid={invalid || undefined}
      className={cn(
        "block w-full rounded-control border border-input bg-field px-3 py-2",
        "text-body text-foreground placeholder:text-placeholder shadow-[var(--field-shadow)]",
        "focus-visible:outline-none",
        invalid
          ? "border-destructive focus-visible:shadow-[var(--invalid-ring)]"
          : "focus-visible:shadow-[var(--focus-ring)]",
        "disabled:cursor-not-allowed disabled:opacity-60",
        className,
      )}
      {...props}
    />
  );
});

export interface FieldProps {
  label: string;
  htmlFor: string;
  hint?: string;
  error?: string;
  children: React.ReactNode;
}

/** Label, control, and one message slot. Every 4xx from this API is a single `detail` string
 *  (spec 3), so the message slot is one line and never a per-field map. */
export function Field({ label, htmlFor, hint, error, children }: FieldProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className="text-label font-medium text-foreground">
        {label}
      </label>
      {children}
      {error ? (
        <p className="text-caption text-destructive-text">{error}</p>
      ) : hint ? (
        <p className="text-caption text-helper">{hint}</p>
      ) : null}
    </div>
  );
}
