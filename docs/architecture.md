# Architecture

Fill this in before the first commit. `tools/layers.json` must list the same layers in
the same order; `python tools/layers.py` enforces it.

## Layers

Code in a layer may import only from its own layer and the layers above it in this table.

| Order | Layer (folder under `src/`) | Holds | May import |
| --- | --- | --- | --- |
| 1 | `types` | Domain types and generated schema types | Nothing else in `src/` |
| 2 | `config` | Settings and feature flags | `types` |
| 3 | `repo` | Data access | `types`, `config` |
| 4 | `service` | Business rules | `types`, `config`, `repo` |
| 5 | `runtime` | HTTP handlers, jobs, queues | Layers 1–4 |
| 6 | `ui` | Screens and components | Layers 1–5 |

Rename or remove layers to fit the product, then update `tools/layers.json`.

## Generated code

| Source of truth | Command | Generated paths (agents do not edit) |
| --- | --- | --- |
| `<schema file>` | `<generate command>` | `src/types/generated/` |

## Rules a check enforces

List each rule with the check that enforces it. A rule with no check belongs in the
failure review's list of fixes to make.

| Rule | Enforced by |
| --- | --- |
| No import goes up a layer | `tools/layers.py` |
| Approved requirements and tests do not change without approval | `tools/intent.py guard` |
