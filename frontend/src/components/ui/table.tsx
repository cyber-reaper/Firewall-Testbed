import * as React from "react";

import { cn } from "@/lib/cn";

export type Density = "comfortable" | "compact";

/** `data-density` drives row height from the shared token file, so this table measures the same
 *  as every other PolarStrike table without one hardcoded height here. The wrapper scrolls
 *  horizontally so a wide order table never widens the page. */
export function Table({
  className,
  density = "comfortable",
  ...props
}: React.TableHTMLAttributes<HTMLTableElement> & { density?: Density }) {
  return (
    <div className="w-full overflow-x-auto scrollbar-thin">
      <table
        data-density={density}
        className={cn("w-full border-collapse text-body-sm", className)}
        {...props}
      />
    </div>
  );
}

export function THead({ className, ...props }: React.HTMLAttributes<HTMLTableSectionElement>) {
  return <thead className={cn("border-b border-border text-left", className)} {...props} />;
}

export function TBody({ className, ...props }: React.HTMLAttributes<HTMLTableSectionElement>) {
  return <tbody className={cn("[&_tr]:border-b [&_tr]:border-border", className)} {...props} />;
}

export function TR({ className, ...props }: React.HTMLAttributes<HTMLTableRowElement>) {
  return <tr className={cn("hover:bg-accent/60", className)} {...props} />;
}

export function TH({ className, ...props }: React.ThHTMLAttributes<HTMLTableCellElement>) {
  return (
    <th
      className={cn("px-3 text-label font-medium text-foreground/80 align-middle", className)}
      {...props}
    />
  );
}

export function TD({ className, ...props }: React.TdHTMLAttributes<HTMLTableCellElement>) {
  return <td className={cn("px-3 align-middle", className)} {...props} />;
}
