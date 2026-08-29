"use client";

import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatMoney, isPositive } from "@/lib/money";
import {
  appliedPromo,
  describePromo,
  normalisePromoCode,
  promoRefusal,
  useApplyPromo,
  usePublicPromos,
  useRemovePromo,
  type Cart,
} from "@/lib/services/promos";

/** Public codes, listed rather than auto-applied: choosing between two offers is a normal thing a
 *  customer does. This list is also the honest counterpart to the agent's `list_promo_codes`
 *  tool: the shop only ever shows what `/promos` returns, which is public, active and in-window
 *  by definition. */
function PublicCodes({ onPick }: { onPick: (code: string) => void }) {
  const promos = usePublicPromos();
  const codes = promos.data?.results ?? [];
  if (promos.isPending || promos.isError || codes.length === 0) return null;

  return (
    <div className="flex flex-col gap-2">
      <p className="text-caption text-foreground/75">Current codes</p>
      <ul className="flex flex-wrap gap-2">
        {codes.map((promo) => (
          <li key={promo.code}>
            <button
              type="button"
              onClick={() => onPick(promo.code)}
              className="rounded-pill border border-border px-3 py-1 text-caption hover:bg-accent focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
            >
              <span className="font-mono">{promo.code}</span>
              <span className="text-foreground/75"> · {describePromo(promo)}</span>
              {isPositive(promo.min_subtotal) ? (
                <span className="text-foreground/60"> · over {formatMoney(promo.min_subtotal)}</span>
              ) : null}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function PromoForm({ cart }: { cart: Cart }) {
  const applyPromo = useApplyPromo();
  const removePromo = useRemovePromo();
  const [code, setCode] = React.useState("");

  const applied = appliedPromo(cart);
  const rejection = promoRefusal(applyPromo.error);

  if (applied) {
    return (
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between gap-2 rounded-control border border-success/40 bg-success/8 px-3 py-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="success">Applied</Badge>
            <span className="font-mono text-body-sm text-foreground">{applied.code}</span>
            <span className="text-caption text-foreground/80">{describePromo(applied)}</span>
          </div>
          <Button
            size="sm"
            variant="ghost"
            disabled={removePromo.isPending}
            onClick={() => removePromo.mutate()}
          >
            Remove
          </Button>
        </div>
        {!applied.stackable ? (
          <p className="text-caption text-foreground/75">
            This code cannot be combined with another. Remove it first to try a different one.
          </p>
        ) : null}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <form
        className="flex items-start gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          applyPromo.mutate({ data: { code: normalisePromoCode(code) } });
        }}
      >
        <div className="flex-1">
          <label htmlFor="promo-code" className="sr-only">
            Promo code
          </label>
          <Input
            data-testid="promo-input"
            id="promo-code"
            value={code}
            aria-invalid={applyPromo.isError}
            aria-describedby={rejection ? "promo-code-error" : undefined}
            onChange={(event) => setCode(event.target.value)}
            placeholder="SPRING25"
            className="font-mono uppercase"
          />
        </div>
        <Button
          data-testid="promo-apply"
          type="submit"
          variant="secondary"
          disabled={applyPromo.isPending || !code.trim()}
        >
          {applyPromo.isPending ? "Checking…" : "Apply"}
        </Button>
      </form>

      {rejection ? (
        <div
          id="promo-code-error"
          role="alert"
          className="flex flex-col gap-1 rounded-control border border-destructive/40 bg-destructive/8 px-3 py-2"
        >
          <p className="text-body-sm font-medium text-destructive-text">{rejection.headline}</p>
          {rejection.advice ? (
            <p className="text-caption text-foreground/85">{rejection.advice}</p>
          ) : null}
        </div>
      ) : null}

      <PublicCodes
        onPick={(picked) => {
          setCode(picked);
          applyPromo.reset();
        }}
      />
    </div>
  );
}
