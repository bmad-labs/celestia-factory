# Run 2026-12-07-03 — TC-9.19-01 (turn-end contract)

Host `factory-lab`. Court: real Claude Code 2.1.308, real GitHub App, scratch repo
`bmad-labs/celestia-factory-test`. Case: `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md`.

## Fixture

The case needs five idle Roles and one unacked App Validator → Delivery Manager item for scenario 1.

`fixture/setup.sh` runs in the guest:

1. Stops the court, removes the old worktrees, deletes `origin/factory/state` and clears the registry
   session state (keeps `runtime.json`, `meter.json`, `app-identity.json`).
2. Resets `main`, deploys `runtime/celestia/` and `VERSION`, keeps `budget_usd_per_day = 250.0`, pushes.
3. Resets `staging`, seeds the three `todo-cli.4/.5/.6` specs as **done** (no ready Story), so the DM
   claims nothing and every Role idles.
4. Starts the court in the GUI session.
5. Appends one `inbox.item` to the Delivery Manager's inbox: `agent: lab-1-validator`, `item: message`,
   summary "todo-cli.4 passed validation at d049ace9; the Review Lead has no request yet." It is a
   fixture, not a runner write; the record is schema-valid and stays in the evidence.

The five scenarios then type into the DM, Review Lead, Operations Director, Architect and PO panes.

## Evidence

The runner writes `evidence/` under this folder in the guest. Copy it to the host before any host→guest
sync with `--delete`. Record the result in the Story spec's `## Verification` and the test-plan row.
