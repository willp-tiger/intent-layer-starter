# Docs

The record of how this system is built. `AGENTS.md` links here; agents read these files
before they change the areas they cover. Keep each file short and current: CI cannot
check that a document is true, so the weekly failure review updates any file that misled
an agent.

| File | What it holds | Owner |
| --- | --- | --- |
| `glossary.md` | Plain-language definitions of every term used in these docs | Everyone |
| `for-approvers.md` | How a product manager reads a spec and records approval | Product |
| `architecture.md` | Layers, what each may import, and where generated code lives | Engineering |
| `working-agreement.md` | Capacity policy, work-in-progress limits, review limits, measures | Product and engineering |
| `holdout-tests.md` | Where the tests agents cannot see live, and how CI runs them | Engineering |

Add a file when the failure review finds that agents keep missing the same context.
Link it from the Map in `AGENTS.md`.
