# Intent Layer starter

A template for starting a new software project where AI agents write the code. People
write and approve intent: outcomes, specs, and a locked test for every requirement. The
checks here make that approval binding, send every choice an agent made alone to a named
owner, and turn every failure into a fix in the repository so it does not recur.

**Start with [GETTING_STARTED.md](GETTING_STARTED.md).** It walks through setup in 6
phases, each with a checklist and a gate.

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
| `intent.py outcome OUT-1 "Goal"` | Creates an outcome file |
| `intent.py new PAY-013 "Title"` | Creates a spec from the template |
| `intent.py approve PAY-013 --role tests` | Records 1 person's approval; writes the lock when every role for the tier has approved |
| `intent.py check` | What CI runs: specs, locks, risk tiers, decision ledgers, outcomes, failure log |
| `intent.py trace` | Requirement-to-test coverage |
| `intent.py decisions` | Open decisions, oldest first |
| `intent.py failures` | Failure causes, fixes, and the repeat-failure rate |
| `intent.py status` | Each outcome's specs with coverage and open decisions |
| `layers.py` | Fails any import that goes up an architecture layer |

## Try it in 5 minutes

```sh
R=examples/payments
python tools/intent.py --root $R check       # passes, with 1 open decision
python tools/intent.py --root $R status      # outcome, spec, coverage, open decisions
python tools/intent.py --root $R failures    # 4 failures, 1 recurred

# An agent weakens a locked test to get a green build:
sed -i 's/assert order.charged == before/pass/' $R/python/tests/test_webhook.py
python tools/intent.py --root $R check       # fails: approved oracle was modified
git checkout $R/python/tests/test_webhook.py # or undo the edit by hand
```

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
- The lock shows that tests did not change. It does not show that the tests are good.
  Reviewing them is the job of the person in the `tests` role.
- The decision ledger depends on the agent listing its choices. Hidden tests and the
  weekly failure review catch what it leaves out.
- The white paper's build record, same-behavior check, and rebuild by requirement are not
  in this kit.
