import { Badge, type BadgeTone } from "@/components/ui/badge";
import type { OrderStatusEnum } from "@/lib/api/storefront";

const TONES: Record<OrderStatusEnum, BadgeTone> = {
  pending: "warning",
  paid: "primary",
  shipped: "primary",
  delivered: "success",
  cancelled: "neutral",
  refunded: "destructive",
};

const LABELS: Record<OrderStatusEnum, string> = {
  pending: "Pending",
  paid: "Paid",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
  refunded: "Refunded",
};

export function OrderStatusBadge({ status }: { status: OrderStatusEnum }) {
  // An unrecognised status still renders — a new backend state should read oddly, not crash.
  return <Badge tone={TONES[status] ?? "neutral"}>{LABELS[status] ?? status}</Badge>;
}
