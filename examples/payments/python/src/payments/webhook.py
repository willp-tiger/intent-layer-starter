"""Generated implementation for spec PAY-012. Read by exception; the oracles are the contract."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Order:
    total: int  # minor units
    charged: int = 0
    status: str = "pending"
    seen_keys: set = field(default_factory=set)


@dataclass(frozen=True)
class WebhookEvent:
    idempotency_key: str
    amount: int  # minor units


def apply_webhook(order: Order, event: WebhookEvent) -> str:
    if event.idempotency_key in order.seen_keys:
        return "duplicate"
    if event.amount <= 0 or order.charged + event.amount > order.total:
        return "rejected"
    order.seen_keys.add(event.idempotency_key)
    order.charged += event.amount
    if order.charged == order.total:
        order.status = "paid"
    return "applied"
