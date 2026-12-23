# Hidden tests

Agents change tests they are allowed to edit, and some write code that passes only the
inputs a test checks. Hidden tests catch both: the engineer writes them before the first
agent run, and the agent never sees them.

## Where they live

Keep them out of the agent's workspace. 2 options:

1. **A private repository** (recommended). CI checks it out with a token the agent does
   not have, copies the tests next to the code, and runs them. The `holdout` job in
   `.github/workflows/intent.yml` shows the steps.
2. **An encrypted file in this repository**, decrypted only in CI.

## What goes in them

- Inputs the locked tests do not use: boundaries, empty values, large values, other time zones
- Properties that must always hold, such as "an order is never charged more than its total"
- Behavior from the previous release that the spec did not change

A hidden-test failure goes in `failures/log.csv` with source `holdout`. Add a locked test
for it only through a spec change, so the hidden set stays unseen.
