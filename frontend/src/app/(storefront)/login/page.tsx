import type { Metadata } from "next";
import { Suspense } from "react";

import { LoginForm } from "@/components/storefront/auth-forms";

export const metadata: Metadata = { title: "Sign in" };

/** The form reads `?next=` with `useSearchParams`, which Next requires a suspense boundary around
 *  so the rest of the route can still be prerendered. */
export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}
