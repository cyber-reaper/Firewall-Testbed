"use client";

/** What every screen on the admin write surface shares: who may open it, and how fresh it is.
 *
 *  Deliberately NOT part of `services/console.ts`, which sits next door and reads the same
 *  application. The console is support-tier and read-only, and its module docstring turns on both
 *  of those facts. This surface is admin-tier and it writes, which is a different gate, a
 *  different cache discipline (a write here changes numbers the console is showing on another
 *  tab, not only the list it came from) and a different sentence to show somebody who is refused.
 *
 *  The split is the backend's own. `console/urls.py` mounts the read routes under `/admin/` on
 *  `IsSupportOrAbove` and the write routes under `/admin/manage/` on `IsAdmin`, and its comment
 *  says why the prefix is load-bearing rather than decorative. Mirroring that split in the
 *  frontend keeps the authority tier legible from the route in both halves of the application.
 */
import type { UserRoleEnum } from "@/lib/controllers/model";
import { useSession } from "@/lib/services/session";

export type { UserRoleEnum };

/** The same thirty seconds the console uses, for the same reason: short enough that a page left
 *  open while a benchmark runs is not lying, long enough that clicking between eight screens does
 *  not re-issue every query. A write invalidates its own caches explicitly, so this figure only
 *  governs how stale a screen nobody is editing gets. */
export const ADMIN_STALE_MS = 30_000;

export interface AdminAccess {
  /** The session is still being established. Nothing else here means anything yet. */
  checking: boolean;
  /** The signed-in account's own row id, or null when nobody is signed in.
   *
   *  Carried because this surface can edit the account that is using it. The Roles screen
   *  compares it against the row under the cursor so that demoting yourself is confirmed rather
   *  than discovered afterwards, and there is no other way to tell your own row from the twenty
   *  others on the page. */
  id: number | null;
  email: string | null;
  /** The role the signed-in account holds, or null when nobody is signed in. */
  role: UserRoleEnum | null;
  allowed: boolean;
}

/** Whether this browser may open the admin console.
 *
 *  This decides what to DRAW, never what the caller may do. Every route behind these screens is
 *  `IsAdmin` on the server and answers 403 regardless of what this returns, so the only thing
 *  riding on it is whether a refused operator sees eight screens of identical error panels or one
 *  sentence saying which role they hold and which one the surface needs.
 *
 *  `support` is refused here and admitted to `/console`, which is the distinction worth showing
 *  rather than hiding behind a redirect: the read console and the write surface are two tiers of
 *  one staff account system, and a support user meeting that boundary is the application
 *  demonstrating its own authority ladder.
 */
export function useAdminAccess(): AdminAccess {
  const { data: user, isPending } = useSession();
  return {
    checking: isPending,
    id: user?.id ?? null,
    email: user?.email ?? null,
    role: user?.role ?? null,
    allowed: user?.role === "admin",
  };
}
