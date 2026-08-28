import type { Metadata } from "next";

import { OrdersView } from "@/components/storefront/orders-view";

export const metadata: Metadata = { title: "Orders" };

export default function OrdersPage() {
  return <OrdersView />;
}
