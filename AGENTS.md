# Agent instructions

This repo uses the Intent Layer. People own outcomes, specs, approved tests, and decisions.
You own the implementation. These rules apply to every coding agent.

## Map

- `docs/architecture.md`: layers and what each may import. Read it before adding a file.
- `docs/working-agreement.md`: limits on work in progress and review size.
- `specs/<ID>-<slug>/spec.md`: what to build. The source of truth for behavior.
- `specs/<ID>-<slug>/decisions.md`: the decision ledger. You add rows; people decide them.
- `specs/<ID>-<slug>/oracles.lock`: the approval. Never edit it.
- `outcomes/`: the goals specs serve. `prototypes/`: throwaway variants, never imported.
- `failures/log.csv`: past failures and the fix for each. Read the causes before you start.
- `examples/payments/`: a worked spec, ledger, failure log, and outcome.

## Workflow

1. Find the spec for the task. If the change alters behavior and no spec covers it, draft
   one with `python tools/intent.py new <ID> "<Title>"` and stop for human review.
2. For each requirement, write a test tagged `REQ: <requirement id>` and list it in the
   spec's Verification table. Show that it fails before you implement.
3. Wait for approval. People run `intent approve`; the lock appears when every role has approved.
4. Implement until the locked tests pass. Run the checks under Commands.
5. Add a row to `decisions.md` for every choice you made that no requirement covered:
   the question, what you chose, a risk tier, and the owner (the spec's owner unless the
   choice touches money, personal data, or security). Status `open`, today's date.
6. Report by requirement id: which passed, the evidence, and the decisions you added.

## Rules

- Never run `intent approve`. Approval is a human action.
- Never edit `oracles.lock` or `approvals.json`.
- Never edit, skip, weaken, or delete a test listed in an approved spec. If one looks wrong,
  stop and say which requirement it contradicts.
- Never weaken, remove, or relax a contract or precondition in a proof oracle to make
  verification pass. Stop and name the requirement it belongs to instead.
- Never change the Requirements or Contracts of an approved spec, or its risk tier.
- Never change a decision's status. Owners do that.
- Never edit `tools/layers.json` or `intent.json` to make a check pass. Fix the code instead.
- Do not edit generated files listed below. Change the schema and run the generator.
- If a requirement is unclear, ask. Do not guess.
- Small changes with no behavior change (typos, renames, dependency updates) need no spec.

## Do not edit (generated)

- <!-- e.g. src/types/generated/ -->

## Commands

- All tests: <!-- e.g. pytest, npm test -->
- Generate code: <!-- e.g. npm run generate -->
- Start the app on this branch: <!-- e.g. make dev -->
- Spec checks: `python tools/intent.py check`
- Layer check: `python tools/layers.py`
- Coverage by requirement: `python tools/intent.py trace`
