# Outcomes

One file per stakeholder goal, created with `python tools/intent.py outcome OUT-1 "<goal>"`.
Each outcome names its owner, its measure, a baseline, a target, and the next review.
Specs point to it with `outcome: OUT-1` in their front matter. `python tools/intent.py status`
reports each outcome's specs with their coverage and open decisions.
See `examples/payments/outcomes/` for a filled-in outcome.
