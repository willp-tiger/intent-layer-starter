# Decision ledger: PAY-012

Every choice the agent made that no requirement covered. The agent adds rows after each
run; the owner ratifies (name the new requirement in Resolution), rejects (say what must
change), or lets a low-risk row expire. `intent check` fails on an open high-risk row.

| ID | Question | Agent's choice | Risk | Owner | Status | Opened | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- |
| D1 | Does a rejected webhook use up its idempotency key? | No: the same key can be applied later with a valid amount | standard | @payments-pm | open | 2026-12-18 | |
| D2 | What is logged for a duplicate webhook? | Order id, key, and the full provider payload | high | @security-lead | rejected | 2026-12-15 | Payload can hold card data. Log order id and key only (Non-functional, line 2) |
| D3 | Which HTTP status does a duplicate return? | 200, so the provider stops retrying | low | @payments-eng | expired | 2026-11-20 | Expired after 14 days without objection |
