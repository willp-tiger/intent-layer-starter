# Getting started on a new project

This guide sets up a new project in the order that works: the environment the agents
work in comes first, the product second. Each phase ends with a gate. Do not start the
next phase until the gate passes.

Expect the first week to be slower than coding by hand. OpenAI's team reported the same
when it built a product with no hand-written code: early progress was slow because the
environment was underspecified. Every gap you close in week 1 is one the agents do not
hit again.

| Phase | When | Result |
| --- | --- | --- |
| 0. Decide before the first commit | Half a day | Stack, architecture layers, approvers, working agreement |
| 1. Set up the repository for agents | Days 1–2 | Agent map, generators, fast checks, CI with branch protection |
| 2. Write the first outcome and spec | Days 2–3 | 1 outcome, prototypes, 1 approved spec with locked tests |
| 3. Deliver the first feature with 1 agent | Week 1 | 1 feature from spec to accepted demo, every failure fixed in the repo |
| 4. Make the loop a habit | Week 2 | Weekly failure and decision reviews |
| 5. Scale | Weeks 3–4 | Parallel agents within work-in-progress limits |

## Who approves

`intent.json` sets who approves a spec at each risk tier. The change sets the tier, not
the author. An agent's approval never counts: `intent approve` refuses to run in CI.

| Role in `intent.json` | Product team | Solo forward deployed engineer (FDE) |
| --- | --- | --- |
| `requirements` | Product manager | Customer stakeholder |
| `tests` | Engineer | FDE |
| `security` (high risk only) | Security or compliance reviewer | Customer's security or engineering owner |

| Risk tier | Examples | Approvers |
| --- | --- | --- |
| `low` | Copy, a change behind a flag | 1 person in any role |
| `standard` | Behavior customers see | `requirements` and `tests`, 2 different people |
| `high` | Money, personal data, security | `requirements`, `tests`, and `security` |

## Phase 0. Decide before the first commit

- [ ] **Choose a stack agents work well in.** A typed language, schema-first APIs (OpenAPI,
      JSON Schema, Protobuf, or a typed ORM schema), and widely used frameworks. Agents
      make fewer mistakes where the types and schemas say what is allowed.
- [ ] **Fill in `docs/architecture.md`.** Name the layers and what each may import. Day 0
      is the cheapest time to enforce them.
- [ ] **Set the same layers in `tools/layers.json`.** `python tools/layers.py` fails any
      import that goes up a layer, with an error message that tells the agent how to fix it.
- [ ] **Set approvers.** Edit the tiers in `intent.json` if yours differ, and put the
      approvers' handles in `.github/CODEOWNERS`.
- [ ] **Fill in `docs/working-agreement.md`.** The capacity policy, the work-in-progress
      limits, and the measures. On an FDE engagement, copy the capacity policy into the
      statement of work.

**Gate:** `python tools/intent.py check` and `python tools/layers.py` pass on the empty repo.

## Phase 1. Set up the repository for agents

- [ ] **Keep `AGENTS.md` short.** It is a map of about 100 lines that points to `docs/`. Fill
      in its Commands section. Claude Code and Gemini load it through `CLAUDE.md` and
      `.gemini/settings.json`; Codex reads it directly.
- [ ] **Add generators.** Pick the schema that is the source for types, API clients, and
      database models. Add one command that regenerates them, and list the generated paths
      under "Do not edit" in `AGENTS.md`.
- [ ] **Make feedback fast.** One command runs every test in under a minute. The app starts
      on any branch with one command, so an agent can check its own work.
- [ ] **Add your test job** to `.github/workflows/intent.yml` where it says `TODO`.
- [ ] **If you use a verified language** (for example Anthropic's Rattle), run its prover
      in that same job and fail the build when verification is turned off, so a green build
      always means the proofs ran. The commented step in `.github/workflows/intent.yml`
      rejects Rattle's `--unproved` flag. Record proofs as `proof` oracles in the spec's
      Verification table; they are hashed and locked like tests.
- [ ] **Turn on branch protection** for `main`: require the `intent` workflow to pass and
      require review from code owners. This is what makes approval a human act.

**Gate:** an agent opens a pull request for a trivial change, and CI runs the layer check,
the spec check, and the tests on it.

## Phase 2. Write the first outcome and spec

- [ ] **Create the outcome.** `python tools/intent.py outcome OUT-1 "<goal>" --owner @pm`.
      Fill in the measure, baseline, target, and next review date.
- [ ] **Prototype before the spec.** Have the agent build 2–3 variants in
      `prototypes/OUT-1/` that differ on a named dimension. Hold at most 2 feedback sessions
      per question, then choose. Label each behavior of the chosen variant intended,
      accidental, or unknown (`prototypes/README.md`).
- [ ] **Draft the spec.** `python tools/intent.py new <ID> "<title>" --owner @pm`, then set
      `outcome: OUT-1` and the risk tier. Intended behaviors become requirements. Unknown
      behaviors are answered before approval.
- [ ] **Have the agent write the tests.** Each test carries `REQ: <ID>.<n>`, and the spec's
      Verification table lists it. Run them and confirm they fail for the right reason.
- [ ] **Write the hidden tests.** Before the first agent run, the engineer writes extra
      tests the agent never sees (`docs/holdout-tests.md`).
- [ ] **Approve.** Each approver runs `python tools/intent.py approve <ID> --role <role>`.
      The lock is written once every role for the tier has approved. The product manager's
      guide to this step is [docs/for-approvers.md](docs/for-approvers.md).

**Gate:** the spec is approved and locked, and its tests fail because the code does not exist yet.

## Phase 3. Deliver the first feature with 1 agent

Run 1 agent at a time in this phase, so every failure is visible.

- [ ] **Let the agent implement** until the locked tests pass.
- [ ] **Never fix the agent's code by hand without fixing the system.** When you are about
      to edit the code, stop and ask what the agent was missing. Log it in
      `failures/log.csv`, then add the fix in this order of preference:
      1. A generator, so the agent no longer writes that code
      2. A lint rule or structural test whose message says how to fix the problem
      3. A test tagged to a requirement
      4. A document in `docs/`, linked from `AGENTS.md`
      5. A line in `AGENTS.md`, as a last resort: instructions are the weakest fix
- [ ] **Decide what the spec left open.** The agent lists every choice no requirement
      covered in the spec's `decisions.md`. Each owner ratifies it into a new requirement
      with a test, rejects it, or lets a low-risk row expire. On an FDE engagement, the
      owners are people at the customer.
- [ ] **Prove it.** The tests pass by requirement (`python tools/intent.py trace`), the hidden
      tests pass, and the stakeholder accepts a demo.

**Gate:** 1 feature went from spec to passing tests with no hand edits to product code,
and its ledger has no open standard-risk or high-risk rows.

## Phase 4. Make the loop a habit

- [ ] **Hold a weekly 30-minute failure review.** Run `python tools/intent.py failures`.
      For each cause that recurred, replace the earlier fix with a stronger one from the
      list in Phase 3. A solo FDE does this alone in 15 minutes, and monthly with other FDEs
      to move fixes into the shared toolkit.
- [ ] **Review open decisions weekly.** Run `python tools/intent.py decisions`. Expire
      low-risk rows that are past their window.
- [ ] **Review by requirement.** Pull requests use the template in `.github/`: results by
      requirement, decisions added, and failures fixed.

**Gate:** 2 weeks in a row with no recurrence of a failure that already had a fix.

## Phase 5. Scale

- [ ] **Run agents in parallel** up to the limits in `docs/working-agreement.md`. The limit
      is on work waiting for a person, not on agents.
- [ ] **Read code by exception:** security, money, concurrency, data migrations, a failing
      test, and a random sample.
- [ ] **Report by outcome.** `python tools/intent.py status` shows each spec's coverage and
      open decisions. Share it in the weekly demo.
- [ ] **Track 3 measures:** how often a fixed failure recurs, the share of failures found
      after merge, and the time from a change to its test result.

## Later

Three parts of the full build are not in this kit: the build record, the same-behavior
check across runs, and rebuild by requirement. Add them only after phases 0–5 hold.
