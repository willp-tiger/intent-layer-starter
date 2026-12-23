// Oracles for spec PAY-012. Human-approved and hash-locked: do not edit without re-approval.
import fc from "fast-check";
import { describe, expect, it } from "vitest";

import { applyWebhook, newOrder } from "../src/payments/webhook";

const events = fc.array(
  fc.record({
    idempotencyKey: fc.constantFrom("k1", "k2", "k3", "k4"),
    amount: fc.integer({ min: -50, max: 500 }),
  }),
  { maxLength: 30 },
);
const totals = fc.integer({ min: 1, max: 1000 });

describe("PAY-012 webhook idempotency", () => {
  // REQ: PAY-012.1
  it("a key changes the order at most once", () => {
    fc.assert(
      fc.property(totals, events, (total, stream) => {
        const order = newOrder(total);
        const applied = new Set<string>();
        for (const event of stream) {
          const before = order.charged;
          const result = applyWebhook(order, event);
          if (applied.has(event.idempotencyKey)) {
            expect(result).toBe("duplicate");
            expect(order.charged).toBe(before);
          }
          if (result === "applied") applied.add(event.idempotencyKey);
        }
      }),
    );
  });

  // REQ: PAY-012.2
  it("is never charged above total, and rejects leave the order unchanged", () => {
    fc.assert(
      fc.property(totals, events, (total, stream) => {
        const order = newOrder(total);
        for (const event of stream) {
          const before = { charged: order.charged, status: order.status, keys: order.seenKeys.size };
          const result = applyWebhook(order, event);
          expect(order.charged).toBeGreaterThanOrEqual(0);
          expect(order.charged).toBeLessThanOrEqual(order.total);
          if (result === "rejected") {
            expect(order.charged).toBe(before.charged);
            expect(order.status).toBe(before.status);
            expect(order.seenKeys.size).toBe(before.keys);
          }
        }
      }),
    );
  });

  // REQ: PAY-012.3
  it("status is paid exactly when fully charged", () => {
    const order = newOrder(100);
    expect(applyWebhook(order, { idempotencyKey: "k1", amount: 60 })).toBe("applied");
    expect(order.status).toBe("pending");
    expect(applyWebhook(order, { idempotencyKey: "k2", amount: 40 })).toBe("applied");
    expect(order.status).toBe("paid");
  });
});
