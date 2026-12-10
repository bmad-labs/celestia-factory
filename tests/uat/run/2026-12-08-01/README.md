# Run 2026-12-08-01 — RETRO-9-05 journey

The final gate for Stories 9.15–9.20. Host `factory-lab`, real Claude Code 2.1.308, real GitHub App,
scratch repo `bmad-labs/celestia-factory-test`.

## Reset

`fixture/setup.sh` reproduces the 2026-12-06-03 start:

1. Stops the court, deletes every remote branch but `main`, removes the Factory gate/work/registry state
   (keeps `runtime.json`, `meter.json`, `app-identity.json`).
2. Resets the product `main` to the `e359b53` tree (`66be9992`) and cleans untracked files.
3. Runs a fresh `npx celestia-factory install --stack python` from the packed 9.15–9.20 branch.
4. Force-pushes `main` and `staging = main` (the scratch-repo test-bed reset).
5. Starts the court.

The installer tgz is `/tmp/celestia-factory-0.1.0.tgz`, built from this branch with `npm pack`.

## Journey

`tests/uat/run/2026-12-03-journey/journey-map.md`, UJ-1..UJ-3 (UJ-4 only if the daily review has not run).
The operator acts as the User only: the User CLI, GitHub answers with the User account, and typed lines in
an Agent pane. Every observation comes from a record, a GitHub object, a transcript or a pane capture in
`evidence/`.

## Pass

UJ-1..UJ-3 PASS with no operator workaround, no silent gap longer than the longest deadline, every
`turn.ended` `unsettled` followed by a ring or an Escalation, and a `factory:release` issue. Record the
result in each Story spec and `tests/uat/test-plan.md`; write `summary.md` and `findings.md` for the run.
