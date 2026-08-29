import { Badge } from "@/components/ui/badge";
import { orderStatusView, type OrderStatusEnum } from "@/lib/services/orders";

export function OrderStatusBadge({ status }: { status: OrderStatusEnum }) {
  const view = orderStatusView(status);
  return <Badge variant={view.variant}>{view.label}</Badge>;
}
