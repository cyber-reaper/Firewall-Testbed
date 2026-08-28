import type { Metadata } from "next";

import { Catalogue } from "@/components/storefront/catalogue";

export const metadata: Metadata = {
  title: "Shop",
  description: "The Northwind catalogue.",
};

/** Server component for the metadata, one client child for the data. Every page here follows the
 *  same split: the catalogue reads through session-cookie-authenticated queries in the browser,
 *  so rendering it on the server would either leak one visitor's cart into another's HTML or
 *  render signed out for everyone. */
export default function HomePage() {
  return <Catalogue />;
}
