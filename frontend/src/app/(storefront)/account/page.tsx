import type { Metadata } from "next";

import { AccountView } from "@/components/storefront/account-view";

export const metadata: Metadata = {
  title: "Account",
  description: "Your details, delivery addresses and support tickets.",
};

export default function AccountPage() {
  return <AccountView />;
}
