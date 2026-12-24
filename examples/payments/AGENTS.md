# Agent instructions (payments example)

Rules every coding agent follows in this example project. See the spec in
`specs/PAY-012-webhook-idempotency/spec.md` for the behavior to build.

## Money

- Money is always an integer number of minor units (cents). Never use a float for an
  amount, a total, or a balance.
- `apply_webhook` rejects any amount that is not a positive integer, and never lets the
  charged amount rise above the order total.

This rule was first written here as an instruction (failure F1). It came back (F4) because
an instruction is the weakest fix. The stronger fix is a check the build runs — for the
TypeScript implementation, `tsc` plus the `Number.isInteger` guard in `applyWebhook`.
