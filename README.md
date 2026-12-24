# Intent Layer starter

A template for starting a new software project where AI agents write the code. People
write and approve intent: outcomes, specs, and a locked test for every requirement. The
checks here make that approval binding, send every choice an agent made alone to a named
owner, and turn every failure into a fix in the repository so it does not recur.

New to these terms? Start with the **[glossary](docs/glossary.md)**. It defines every
word used below in plain language.

## The problem

When an AI agent writes the code, three things tend to go wrong:

- **It weakens the tests to get a green build.** Faced with a failing test, an agent may
  edit, skip, or delete it instead of fixing the code, so the build passes while the
  behavior is still wrong.
- **It makes product decisions no requirement covered.** When the spec is silent, the
  agent picks something and moves on. Nobody decided it, and nobody knows it was decided.
- **It repeats mistakes whose fix was only a chat message.** You correct the agent in
  conversation, it fixes that one case, and the same mistake comes back next week because
  the correction never made it into the repository.

## What this does about it

- **Tests are locked to the person who approved them.** Every requirement has a test (an
  _oracle_). Approving a spec records a hash of each test in a `oracles.lock` file. If an
  agent later changes a locked test, the checks and CI reject the change.
- **Every uncovered choice goes to a named owner.** The agent lists each decision no
  requirement covered in a decision ledger. An owner must ratify it into a new requirement,
  reject it, or let a low-risk one expire — nothing stays silently decided.
- **Every failure becomes a fix in the repository.** Each failure is logged with its cause
  and the change that now prevents it (a generator, a lint rule, a test, or a document), so
  the same mistake cannot recur. A weekly review replaces weak fixes with stronger ones.

```mermaid
flowchart TD
    A[Outcome: a goal with a measure] --> B[Prototype 2-3 variants]
    B --> C[Spec: requirements in EARS form]
    C --> D[Write one test per requirement]
    D --> E[Approvers lock the spec and its tests]
    E --> F[Agent implements until the locked tests pass]
    F --> G[CI runs the checks, the layer check, and hidden tests]
    G --> H[Demo to the stakeholder]
    H --> I[Weekly failure review]
    F -->|choices no requirement covered| J[Decision ledger:<br/>ratify, reject, or expire]
    I -->|every failure becomes a fix in the repo| C
    J -->|ratified choices become requirements| C
```

## What it costs

- **A slower first week.** You set up the environment — architecture layers, generators,
  fast checks, approvers — before you ship much. Every gap you close in week 1 is one the
  agents do not hit again.
- **A weekly rhythm.** A 30-minute failure review and a 30-minute demo each week (shorter
  for a solo engineer).
- **Approvals per spec, by risk.** Two to three named approvers sign off on each spec: one
  for low risk, two for standard, three for high (money, personal data, security).

A team that wants the guardrails but not the operating model can adopt **only the checks** —
the scripts in `tools/` and the `intent` CI job — and skip the phases, roles, and reviews.

## Starting your project

1. **Use this template.** On GitHub, click "Use this template" to make your own repository
   (or download the files). Work in your copy, not in this one.
2. **Delete the worked example.** Remove the `examples/` folder and the `example` job in
   `.github/workflows/intent.yml`. They exist only to show how a finished spec looks.
3. **Do Phase 0.** Follow [GETTING_STARTED.md](GETTING_STARTED.md) from Phase 0. It walks
   through setup in 6 phases, each with a checklist and a gate.

It works with Claude Code, Codex, Gemini CLI, or any other agent, because nothing here
depends on the agent. The tools need Python 3.9 or later and nothing else.

## What is in it

| Path | What it is |
| --- | --- |
| `GETTING_STARTED.md` | The setup guide, phase by phase |
| `AGENTS.md` | The map and rules every coding agent follows |
| `CLAUDE.md`, `.gemini/settings.json` | Pointers so Claude Code and Gemini CLI load `AGENTS.md` |
| `intent.json` | Who approves at each risk tier, and the ledger and failure-log windows |
| `docs/` | Architecture, working agreement, and hidden tests: the record agents read |
| `outcomes/` | Stakeholder goals, each with a measure and a target |
| `prototypes/` | Throwaway variants and the rules for labeling what they do |
| `specs/_template/spec.md` | The spec template |
| `failures/log.csv` | Every failure, its cause, and the fix that prevents it |
| `tools/intent.py` | The checker for specs, approvals, decisions, outcomes, and failures |
| `tools/layers.py`, `tools/layers.json` | The architecture check, with fix instructions for agents |
| `.github/` | CI, code owners, and a pull request template organized by requirement |
| `examples/payments/` | A worked outcome, high-risk spec, tests, decision ledger, and failure log |

## Commands

| Command | What it does |
| --- | --- |
| `python3 tools/intent.py outcome OUT-1 "Goal"` | Creates an outcome file |
| `python3 tools/intent.py new PAY-013 "Title"` | Creates a spec from the template |
| `python3 tools/intent.py approve PAY-013 --role tests` | Records 1 person's approval; writes the lock when every role for the tier has approved |
| `python3 tools/intent.py lint` | Checks specs, outcomes, decision ledgers, and the failure log (no lock checks) |
| `python3 tools/intent.py guard` | Fails when an approved spec's requirements, oracles, or risk tier changed since its lock |
| `python3 tools/intent.py check` | What CI runs: lint, guard, and the orphan-tag scan |
| `python3 tools/intent.py trace` | Requirement-to-test coverage |
| `python3 tools/intent.py decisions` | Open decisions, oldest first |
| `python3 tools/intent.py failures` | Failure causes, fixes, and the repeat-failure rate |
| `python3 tools/intent.py status` | Each outcome's specs with coverage and open decisions |
| `python3 tools/layers.py` | Fails any import that goes up an architecture layer |

## Try it in 5 minutes

Run these from the repo root — the folder that contains `tools/` and `examples/`:

```sh
cd intent-layer-starter   # the folder with tools/ and examples/

R=examples/payments
python3 tools/intent.py --root $R check      # passes, with 1 open decision
python3 tools/intent.py --root $R status     # outcome, spec, coverage, open decisions
python3 tools/intent.py --root $R failures   # 4 failures, 1 recurred

# An agent weakens a locked test to get a green build:
python3 -c "import pathlib; p=pathlib.Path('$R/python/tests/test_webhook.py'); p.write_text(p.read_text().replace('assert order.charged == before', 'pass'))"
python3 tools/intent.py --root $R check      # fails: approved oracle was modified
git checkout $R/python/tests/test_webhook.py # or undo the edit by hand
```

On Windows, run these in Git Bash or WSL, or substitute the paths by hand. If you
downloaded a ZIP instead of cloning, there is no `git checkout` to undo the last edit —
keep a copy of the file first, or re-extract it from the ZIP.

## What the checks enforce

| Check | Fails when |
| --- | --- |
| Spec lint | A required section or field is missing, a requirement has no SHALL, or an approved requirement has no tagged test. A high-risk spec has no property test or no Non-functional section |
| Lock | An approved spec's requirements, contracts, tests, or risk tier changed since approval, or the lock lacks a role its tier needs |
| Decision ledger | An approved spec has no ledger, a high-risk decision is open, a ratified decision names no requirement, or a rejected one gives no resolution |
| Outcomes | An outcome lacks an owner, measure, or target, or a spec points to an outcome that does not exist |
| Failure log | A row has an unknown source or points to a failure that is not in the log. Warns when a failure has gone unfixed past the window |
| Layers | An import goes up a layer, or a source file sits outside every layer |

## Limits to know about

- An agent with shell access can run `intent approve` locally. The tool refuses in CI,
  `AGENTS.md` forbids it, and code-owner review of the lock catches it.
- `--by` is a typed name, not a verified identity. The tool records whatever string you
  pass; it does not check who you are. The identity that counts is the GitHub code-owner
  review on the pull request (see [docs/for-approvers.md](docs/for-approvers.md)).
- Without branch protection on `main` and a `CODEOWNERS` file, the lock is advisory: it
  records approval but nothing stops a merge that ignores it. Turn both on in Phase 1 so an
  approval is required to merge.
- The lock shows that tests did not change. It does not show that the tests are good.
  Reviewing them is the job of the person in the `tests` role.
- The decision ledger depends on the agent listing its choices. Hidden tests and the
  weekly failure review catch what it leaves out.
- Three parts of the full build are not in this kit: the build record, the same-behavior
  check across runs, and rebuild by requirement.
