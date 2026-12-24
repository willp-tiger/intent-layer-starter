# Glossary

Plain-language definitions of the terms used across this template. Read it once and the
rest of the docs will make sense.

## Intent Layer

The practice this template sets up: people own the *intent* — the goals, the specs, the
tests, and the decisions — while the AI agent owns the implementation. The "layer" is the
set of files and checks that keep that boundary honest, so an agent cannot quietly change
what was agreed.

## Outcome

A goal stated as a measurable result for a user or the business, not a feature. An outcome
has an owner, a measure, a baseline, and a target — for example, "fewer than 0.1% of
orders are charged twice." Specs exist to serve an outcome. Outcomes live in `outcomes/`.

## Spec

A short document (one to two pages) that describes one piece of work: why it exists, what
it must do, and how that is checked. The spec is the source of truth for behavior. Each
spec lives in `specs/<ID>-<slug>/spec.md`. The template is in `specs/_template/spec.md`.

## Requirement

One checkable behavior, written as a single line in a spec and given an id like `PAY-012.1`.
Every requirement must have at least one test tied to it. A requirement is a statement
about *what* the system does, never *how* it is built.

## EARS and SHALL

EARS (Easy Approach to Requirements Syntax) is a plain pattern for writing requirements so
they are precise and testable. Each requirement uses the word **SHALL** to state a duty of
the system, usually after a trigger or condition:

> **WHEN** a webhook arrives with an event id already processed, **THE SYSTEM SHALL** return
> the original response without charging the order again.

The capitalized words (`WHEN`, `IF`, `THEN`, `THE SYSTEM SHALL`) make the trigger and the
required response easy to spot and easy to test.

## Contract

The part of a spec that states what must be true of a function or an interface — its
preconditions and the postconditions that always hold — without saying how to implement it.
Each contract line becomes a type or a test. Contracts describe behavior; they are not code.

## Oracle

A test tied to a specific requirement. The name comes from testing: an oracle is the thing
that decides whether an output is right. In this template every requirement needs at least
one oracle, and the test file carries a `REQ: <requirement id>` tag so the tooling can match
the test to the requirement.

## Proof oracle

An oracle whose `Kind` is `proof`: instead of a test, it points to a contract or
specification file that a prover checks — for example a verified language such as
Anthropic's Rattle. The template does not adopt any verified language; it just lets you
record a proof as a first-class oracle. A proof oracle is hashed and locked exactly like a
test file, and its `REQ: <requirement id>` tag lives in the contract file. An agent must
never weaken a contract or precondition to make a proof pass (see `AGENTS.md`).

## Lock

The record that a spec and its oracles were approved, stored in
`specs/<ID>-<slug>/oracles.lock`. The lock holds a hash (a fingerprint) of each approved
test and of the requirements. If any of them change afterward, the checks notice the hash
no longer matches and fail until the spec is approved again. The lock is what makes approval
binding rather than advisory.

## Risk tier

How risky a change is, which sets how many people must approve it. There are three tiers:

- **low** — copy changes, a change behind a flag: one person in any role.
- **standard** — behavior customers see: two different people (`requirements` and `tests`).
- **high** — money, personal data, security: three people (`requirements`, `tests`, and
  `security`).

The change sets the tier, not the author. Tiers are configured in `intent.json`.

## Decision ledger

A table (`specs/<ID>-<slug>/decisions.md`) where the agent records every choice it made that
no requirement covered: the question, what it chose, a risk tier, and the owner. An owner
then resolves each row one of three ways:

- **Ratify** — accept the choice and turn it into a new requirement with a test.
- **Reject** — refuse the choice; the engineer records how it was resolved instead.
- **Expire** — let a low-risk row lapse if nobody acts on it before its window closes.

The ledger ensures no product decision stays silently made by the agent.

## Hidden tests

Tests the engineer writes before the first agent run and that the agent never sees. They
catch an agent that weakens a visible test or writes code that only passes the exact inputs
a visible test checks. They live outside the agent's workspace (a private repository or an
encrypted file) and run only in CI. See [holdout-tests.md](holdout-tests.md). (In the
failure log, a hidden-test failure is recorded with the source value `holdout`.)

## Property test

A test that checks a rule which must hold for *many* inputs, not one fixed example — for
instance, "an order is never charged more than its total," checked against hundreds of
generated orders. High-risk specs require at least one property test, because a single
example rarely covers the dangerous cases.

## Gate

A pass/fail checkpoint at the end of each setup phase in `GETTING_STARTED.md`. You do not
start the next phase until the gate passes. Gates keep the setup honest: each one is a
concrete thing that must work, not a judgment call.

## FDE (forward deployed engineer)

An engineer who works embedded with a customer, often alone, building the product with
them. The docs call out the forward deployed engineer (FDE) case because a solo FDE runs a
lighter version of the operating model — fewer approvers, shorter reviews — and the
customer's people fill the approver roles.
