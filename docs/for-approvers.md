# For approvers

This page is for the person who approves a spec in the `requirements` role — usually the
product manager, or the customer stakeholder on a forward deployed engineer (FDE)
engagement. It explains what to read, how to record your approval, and why the GitHub
review is the approval that actually counts.

New to the terms below (spec, oracle, lock, risk tier)? See the
[glossary](glossary.md) first.

## What your approval means

Approving a spec says two things: the requirements describe what the product should do, and
the tests listed against them are the right ones to hold the agent to. Once every required
role has approved, the tooling writes a **lock** that freezes the requirements and the
tests. After that, an agent cannot change a locked test without the checks failing.

## What to read in a spec, and what to skip

Open `specs/<ID>-<slug>/spec.md` and focus on these sections:

- **Intent** — why this exists and what success looks like. If this does not match the
  outcome, stop here.
- **Requirements** — the `SHALL` lines. This is the heart of your review. Each line should
  be one behavior you can picture a user relying on, and together they should cover what you
  actually want. Watch for missing cases, not just wrong ones.
- **Non-goals** — what the change deliberately does not do. Confirm nothing you need is
  parked here by mistake.
- **Open questions** — anything still unanswered. These must be resolved before approval,
  not after.
- **Non-functional** (high-risk specs) — security, privacy, limits. Read this when the
  change touches money or personal data.

You can **skip** the engineering detail unless you are curious:

- **Contracts** — preconditions and postconditions for engineers; the `tests` approver owns
  these.
- **Verification table** — the mapping of requirements to test files; the `tests` approver
  confirms the tests are good. You only need to see that every requirement has a row.
- **Changelog** — a record of edits, not a decision.

## How to approve

Approval is a human action: it never runs in CI, and an agent must never run it. Do it on
the spec's branch.

1. **Check out the branch** the spec is on:

   ```sh
   git fetch
   git checkout <branch-name>      # or: gh pr checkout <PR-number>
   ```

2. **Read the spec** as described above. If anything is unclear or missing, comment on the
   pull request and wait — do not approve.

3. **Record your approval** from the repo root, with your real name:

   ```sh
   python3 tools/intent.py approve <ID> --role requirements --by "Your Name"
   ```

   This records your approval. Once every role the risk tier needs has approved, the tool
   writes `specs/<ID>-<slug>/oracles.lock`. While it is still waiting on other roles, it
   records your approval in a pending file instead.

4. **Commit the result** so the lock travels with the branch:

   ```sh
   git add specs/<ID>-*/
   git commit -m "Approve <ID> (requirements)"
   ```

5. **Push**:

   ```sh
   git push
   ```

## The approval that counts is the GitHub review

The `--by` name you type is just text — the tool does not verify who you are, and anyone
with shell access could type your name. So the command alone is not the real gate.

The approval that actually controls whether code merges is your **code-owner review on the
pull request in GitHub**. With branch protection on `main` and a `CODEOWNERS` file (set up
in Phase 1), GitHub requires a review from the named owner before the branch can merge.
Running `approve` writes the lock on the branch; your GitHub review is what lets it merge.
Do both: run `approve` on the branch, and approve the pull request in GitHub.

## Re-approval when a locked test must change

A locked test is frozen on purpose. Sometimes it genuinely has to change — the requirement
was wrong, or a better test is needed.

When that happens, CI's `python3 tools/intent.py check` fails with a message like *"approved
oracle was modified"* or *"Requirements or Contracts changed since approval."* That failure
is the system working, not a bug.

To re-approve:

1. Engineering updates the spec and the tests on a branch.
2. Because the tests (or requirements, or risk tier) changed, the earlier approvals are
   cleared. The lock is now out of date.
3. **Every role the tier needs approves again**, each running the same `approve` command.
   The tool writes a fresh lock recording the new tests.
4. Review the change the same way you reviewed it the first time — a re-approval is a real
   approval, not a rubber stamp.

If the risk tier itself changed (say a change now touches money), the new tier may need more
approvers than before; the tool will say which roles are still missing.
