---
id: OUT-1
title: No double charges
owner: "@payments-pm"         # usually the product manager; on an FDE engagement, the customer
stakeholder: "Head of customer support"
measure: "Double-charge tickets per 10,000 orders"
baseline: "4.1"
target: "0.5"
review: "2027-02-01"
status: active             # active | met | dropped
---

## Goal

Customers who are charged twice call support, and 1 in 5 of them asks to close their account. Support wants double charges to stop before the holiday peak.

## Specs

Specs that serve this outcome set `outcome: OUT-1` in their front matter.
Run `python tools/intent.py status` to see them with their coverage and open decisions.

## Reviews

- 2026-12-19: measure at 2.3 after PAY-012 shipped to 10% of traffic; decision: continue
