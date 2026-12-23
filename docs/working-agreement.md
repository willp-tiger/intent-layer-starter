# Working agreement

The operating model's limits, in one place. The numbers are starting values; change them
at the weekly failure review when the evidence says so. On a forward deployed engineer
(FDE) engagement, copy the capacity policy into the statement of work.

## Capacity policy

*Example wording. Agree the real policy with the product manager and stakeholders, then
replace the text below. On an FDE engagement, copy the agreed version into the statement
of work.*

For the next 2 quarters, planned scope stays at its current level. Time saved by agents
goes first to fixing the system and to discovery, then to quality, and to added scope last.
Nobody is measured on pull requests, agent sessions, or AI use.

## Limits

| Limit | Starting value (team) | Starting value (solo FDE) |
| --- | --- | --- |
| Active outcomes per product manager | 3 | 2 per engagement |
| Feedback sessions per discovery question | 2 | 2 |
| Spec length | 1–2 pages | 1–2 pages |
| Specs in delivery per engineer | 2 | 1 |
| Changes waiting for review per engineer | 2 | 2 |
| Size of 1 review | 400 changed lines, 60 minutes | 400 changed lines, 60 minutes |

When reverts, incidents, or open decisions rise, approval tightens and fewer agent tasks start.

## Measures

Published to the team. No dashboard ranks people.

| Measure | How it is computed | Where |
| --- | --- | --- |
| Repeat-failure rate | Failures whose cause already had a fix, divided by all failures | `intent failures` |
| Escape rate | Failures found after merge (holdout, incident), divided by all failures | `failures/log.csv` |
| Time to signal | Minutes from a pushed change to its test result | CI run times |
| Open decisions | Rows with status open, by risk | `intent decisions` |
| Requirement coverage | Requirements with a working test | `intent status` |

## Meetings

| Meeting | Length | Who |
| --- | --- | --- |
| Failure review | 30 minutes weekly (solo: 15 minutes) | Engineers, with the product manager when a decision was rejected |
| Demo | 30 minutes weekly | Stakeholder, product manager, engineers |
| Outcome review | Every 6 weeks | Product manager and stakeholders |
