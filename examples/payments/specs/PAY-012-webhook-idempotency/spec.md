---
id: PAY-012
title: Webhook idempotency
status: approved             # draft | approved | shipped | retired
owner: "@payments-team"
outcome: OUT-1
risk: high             # low | standard | high
---

## Intent

Payment providers deliver the same webhook more than once. Customers must never be
charged twice for one payment, and an order must never be charged more than its total.

## Non-goals

- Refunds and partial refunds.
- Retrying calls to the provider.

## Requirements

- PAY-012.1: WHEN a payment webhook arrives with an idempotency key that was already
  applied to the order, THE SYSTEM SHALL leave the charged amount unchanged and return "duplicate".
- PAY-012.2: IF applying a webhook would raise the charged amount above the order total,
  THEN THE SYSTEM SHALL reject the webhook and leave the order unchanged.
- PAY-012.3: WHEN the charged amount equals the order total, THE SYSTEM SHALL set the
  order status to "paid".

## Contracts

```contract
apply_webhook(order, event) -> "applied" | "duplicate" | "rejected"
  requires: event.amount is an integer in minor units (cents)
  ensures:  0 ≤ order.charged ≤ order.total              (always)
  ensures:  each idempotency_key changes the order at most once
  ensures:  order.status == "paid"  exactly when  order.charged == order.total
  examples:
    same key twice            -> "applied", then "duplicate"
    amount larger than total  -> "rejected"
    amount of zero or less    -> "rejected"
```

## Non-functional

- Money is held as integers in minor units. No floats.
- A rejected or duplicate webhook is logged with the order id and idempotency key.

## Verification

| Requirement | Oracle | Kind |
| --- | --- | --- |
| PAY-012.1 | python/tests/test_webhook.py | property |
| PAY-012.2 | python/tests/test_webhook.py | property |
| PAY-012.3 | python/tests/test_webhook.py | example |
| PAY-012.1 | typescript/tests/webhook.test.ts | property |
| PAY-012.2 | typescript/tests/webhook.test.ts | property |
| PAY-012.3 | typescript/tests/webhook.test.ts | example |

## Open questions

- None open. Questions found after approval go to decisions.md.

## Changelog

- ADDED PAY-012.1, PAY-012.2, PAY-012.3 (initial spec)
