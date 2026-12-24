---
id: {{ID}}
title: {{TITLE}}
status: draft          # draft | approved | shipped | retired
owner: "{{OWNER}}"
risk: standard         # low | standard | high (sets who approves: see intent.json)
# outcome: OUT-1      # the outcome this spec serves
---

## Intent

Why this exists, who it is for, and what success looks like. One paragraph.

## Non-goals

- What this change deliberately does not do.

## Prototype

The variant the stakeholders chose (link to `prototypes/`), and its labeled behaviors.
Intended behaviors become requirements. Unknown ones are answered before approval.

## Requirements

One checkable behavior per line, in EARS form. Delete this sentence.

- {{ID}}.1: WHEN <trigger>, THE SYSTEM SHALL <response>.
- {{ID}}.2: IF <unwanted condition>, THEN THE SYSTEM SHALL <response>.

## Contracts

Say what must be true, not how to do it. Each line becomes a type or a test.

```contract
function_name(input) -> Result
  requires: <precondition>
  ensures:  <postcondition that always holds>
  examples:
    <input>  ->  <output>
```

## Non-functional

Security, limits, performance budgets, privacy, logging. Required when risk is high.

## Verification

Every requirement needs at least one row. The oracle file must contain the tag
`REQ: <requirement id>`. Kinds: example, property, e2e, manual, proof. A `proof` oracle
points to a contract or specification file checked by a prover; it is hashed and locked
like a test, and its tag lives in the contract file.

| Requirement | Oracle | Kind |
| --- | --- | --- |
| {{ID}}.1 | tests/path/to/test_file.py | example |

## Open questions

Questions to answer before approval. After approval, open questions go to `decisions.md`.

- 

## Changelog

- ADDED {{ID}}.1, {{ID}}.2 (initial draft)
