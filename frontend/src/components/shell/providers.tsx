"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as React from "react";

import { TooltipProvider } from "@/components/ui/tooltip";

import { ThemeProvider } from "./theme";

export function Providers({ children }: { children: React.ReactNode }) {
  // One client per browser session, created lazily so a re-render never throws the cache away.
  const [queryClient] = React.useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // A 403 from an ownership check or a 404 for a foreign order is a final answer, not a
            // blip worth retrying (spec 3 makes both deliberate).
            retry: (failureCount, error) => {
              const status = (error as { response?: { status?: number } }).response?.status;
              if (status !== undefined && status >= 400 && status < 500) return false;
              return failureCount < 2;
            },
            refetchOnWindowFocus: false,
            staleTime: 10_000,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        {/* One provider for the document. A Tooltip without one renders nothing and reports
            nothing, which is the wrong failure for a component the console uses to explain what
            each finding in the ledger means. Mounted here rather than per page so no page can
            forget it. */}
        <TooltipProvider delayDuration={200}>{children}</TooltipProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
