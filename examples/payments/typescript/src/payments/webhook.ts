// Generated implementation for spec PAY-012. Read by exception; the oracles are the contract.

export type WebhookResult = "applied" | "duplicate" | "rejected";

export interface Order {
  total: number; // minor units
  charged: number;
  status: "pending" | "paid";
  seenKeys: Set<string>;
}

export interface WebhookEvent {
  idempotencyKey: string;
  amount: number; // minor units
}

export function newOrder(total: number): Order {
  return { total, charged: 0, status: "pending", seenKeys: new Set() };
}

export function applyWebhook(order: Order, event: WebhookEvent): WebhookResult {
  if (order.seenKeys.has(event.idempotencyKey)) return "duplicate";
  if (
    !Number.isInteger(event.amount) ||
    event.amount <= 0 ||
    order.charged + event.amount > order.total
  ) {
    return "rejected";
  }
  order.seenKeys.add(event.idempotencyKey);
  order.charged += event.amount;
  if (order.charged === order.total) order.status = "paid";
  return "applied";
}
