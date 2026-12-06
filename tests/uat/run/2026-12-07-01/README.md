# Run 2026-12-07-01 — TC-9.20-01 (Story 9.20 obligations)

Host `factory-lab` (Tart). Court: real Claude Code 2.1.308, real GitHub App, scratch repo
`bmad-labs/celestia-factory-test`. Case: `tests/uat/testcases/TC-9.20-01-every-obligation-has-an-owner-and-a-deadline.md`.

## Fixture

The case needs three ready feature Stories, so this run seeds them on `staging` after deploying the runtime
under test to `main`:

- `todo-cli.4` — `todo count`
- `todo-cli.5` — `todo clear`
- `todo-cli.6` — `todo stats`

`fixture/factory-plan.yaml` appends them to the plan already on `staging`; `fixture/stories.yaml` and
`fixture/stories/*.md` are their unit entries and specs. The plan keeps `approved_by` non-empty, so
`can_claim` accepts the unit; no new Decision Record is written for this test fixture.

`fixture/setup.sh` runs in the guest:

1. Stops the court, removes the old Lab worktrees and the Factory gate/work/registry state, keeping
   `registry/runtime.json`, `registry/meter.json` and `registry/app-identity.json`.
2. Resets `main` to `origin/main`, deploys `runtime/celestia/` and `VERSION`, commits and pushes.
3. Resets `staging` to `origin/staging`, adds the plan, the unit list and the three specs, commits and
   pushes.
4. Switches back to `main` and runs `celestia start .ai-aftifacts/planning-artifacts` in the GUI session.

The court's DM claims `todo-cli.4` first. The case lowers `review_wait_min`, `item_outcome_wait_min`,
`rering_cap` and `escalate_after_min` in `.factory-runtime/config/factory.toml` and restarts between
scenarios.

## Evidence

The runner writes `evidence/` under this folder in the guest. Copy it to the host before any host→guest
sync with `--delete`. The result is recorded in the Story spec's `## Verification` and in
`tests/uat/test-plan.md`.
