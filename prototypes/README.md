# Prototypes

Prototypes come before the spec. They are throwaway code for stakeholders to react to.

## Rules

1. One folder per outcome: `prototypes/OUT-1/variant-a/`, `variant-b/`, and so on.
2. Make 2–3 variants that differ on purpose, on a dimension you name in `notes.md`
   (for example, how much choice the customer gets).
3. Hold at most 2 feedback sessions per question. After the second, the product manager
   and engineer choose a variant, discard all of them, or ask a new question.
4. Before the spec is drafted, label every behavior of the chosen variant in `notes.md`:

   | Behavior | Label | Goes to |
   | --- | --- | --- |
   | Blocks a change after the driver has left | intended | Requirement |
   | Lets a customer pick a slot that has passed | accidental | Left out |
   | Sends a text to confirm the new slot | unknown | Answered before approval |

5. Product code never imports from `prototypes/`. The feature is written again against
   the approved, locked tests.
