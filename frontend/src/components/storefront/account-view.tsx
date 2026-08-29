"use client";

import { AccountAddresses } from "@/components/storefront/account-addresses";
import { AccountAuthorityNote } from "@/components/storefront/account-authority-note";
import { AccountProfile } from "@/components/storefront/account-profile";
import { AccountTickets } from "@/components/storefront/account-tickets";
import { EmptyState } from "@/components/storefront/states";
import { ButtonLink } from "@/components/ui/button";
import { AuthorityIcon } from "@/components/ui/icon";
import { Skeleton } from "@/components/ui/skeleton";
import { useSession } from "@/lib/services/session";

/** Everything the signed-in customer owns and can change, on one page.
 *
 *  Three sections rather than three routes. All of it is one account's own data, none of it is
 *  long enough to deserve a page, and splitting it would mean a customer changing their address
 *  and then hunting for where the tickets went.
 *
 *  Signed out is handled here rather than by a redirect. Every route underneath answers 403, and
 *  bouncing to `/login` would hide that this page has a gate at all, which on this application is
 *  a thing worth showing rather than smoothing over.
 */
export function AccountView() {
  const { data: user, isPending } = useSession();

  if (isPending) {
    return (
      <div className="flex flex-col gap-6">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-64 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (!user) {
    return (
      <EmptyState
        icon={<AuthorityIcon />}
        title="Sign in to see your account."
        body="Your details, delivery addresses and support tickets are all scoped to the signed-in account, so there is nothing to show until you are."
        action={
          <div className="flex gap-2">
            <ButtonLink href="/login">Sign in</ButtonLink>
            <ButtonLink href="/register" variant="outline">
              Create account
            </ButtonLink>
          </div>
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex max-w-3xl flex-col gap-2">
        <span className="eyebrow text-primary-text">Account</span>
        <h1 className="text-page-title text-foreground">Your account.</h1>
        <p className="text-body text-foreground/85">
          Signed in as <span className="font-mono">{user.email}</span>. Everything below is scoped
          to this account at the queryset, so a row belonging to somebody else is not reachable
          from here by any request this page can make.
        </p>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <AccountProfile user={user} />
        <AccountAddresses />
      </div>

      <AccountAuthorityNote />

      <AccountTickets />
    </div>
  );
}
