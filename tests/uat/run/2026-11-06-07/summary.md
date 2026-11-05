# UAT run 2026-11-06-07 — Story 6.5, cases 01–03

Story 6.5 acceptance criterion 1 (`epics.md:1765-1768`, AD-20, AD-12, D10): the look-ahead notice and
wake on the last Story of a work unit, the silence mid-unit, and the repeat claim.

- VM `factory-lab` 192.168.64.50, running when the run started (pid 44301); headless, no desktop step.
- Guest tree: host tree synced with `rsync -a --delete` before the run.
- Guest `PROJECT_ROOT=/Users/admin/celestia-factory`; `RUN_DIR=/Users/admin/uat-6507/tc-6501|tc-6502|tc-6503`.
- Harness `tests/uat/harness/story-3-7/`: `start-harness.sh fresh`, `env.sh` per case, `stop-harness.sh` after.
- Each case ran all of its bash blocks in order in one `bash -s` from `case01.sh` / `case02.sh` / `case03.sh`
  in this folder.
- Each case started clean: `test ! -e /tmp/cfuat-37; echo $?` printed `0` before it.
- One evidence-only line was added to `case02.sh`: `cp "$SPECS/factory-plan.yaml" "$RUN_DIR/evidence/tc-6502-plan.yaml"`
  after the plan is written, because the third block replaces the home and the first plan is otherwise lost.
  It changes no behaviour. TC-6.5-02 was run twice; the second, instrumented run is reported.

| Case | Verdict | Checks with observed values | Evidence |
| --- | --- | --- | --- |
| TC-6.5-01 the last Story rings the PO | PASS | `socket_exit=0` 1, `deployed_exit=0` 1, `cursor_exit=0`; `registered po po Nahida 873`, `registered delivery-manager … 873`; claim `{"status": "ok", … "from": null, "to": "claimed"}`; `move None claimed lab-1`; `items 1`, `item po notice`; `id runner:next-unit:epic-6:99621785815e`; `wakes 1`; `summary The last Story of epic-6 is claimed; the next unit's plan is due. Read the plan and open its Plan PR.`; `ref .ai-aftifacts/planning-artifacts/epics.md` | `evidence/tc-6501/` (`tc-6501-po-inbox.jsonl`, `tc-6501-po-bell.txt`, `tc-6501-claim-record.json`, `tc-6501-facts.txt`, `tc-6501-summary.txt`, `gh-calls.jsonl`) |
| TC-6.5-02 a mid-unit claim writes nothing | PASS | `socket_exit=0` 1, `deployed_exit=0` 1; plan holds 3 Stories of unit `epic-6`; claim 6-1 `status ok`, `move None claimed lab-1`; `items 0` (no `agents/po/inbox.jsonl` written); `wakes 0` (no `po.bell`); second home `socket_exit=0` 1, `deployed_exit=0` 1, claim 6-2 `status ok`, `items 1` | `evidence/tc-6502/` (`tc-6502-plan.yaml`, `tc-6502-facts.txt`, `tc-6502-facts-last.txt`, `tc-6502-moves`… claim files) |
| TC-6.5-03 a repeat claim writes nothing | PASS | 3 × `"status": "ok"` (claim, park, claim); `moves claimed,parked,claimed` with the two claims and the park in the run log; `items 1`, `ids runner:next-unit:epic-6:99621785815e`; `wakes 1`, bell holds one `[factory-wake id=w-1]`; PO session `status idle`, DM `status idle` | `evidence/tc-6503/` (`tc-6503-facts.txt`, `tc-6503-run.json`, `tc-6503-po-inbox.jsonl`, `tc-6503-po-bell.txt`, `tc-6503-sessions.json`) |

## Observed details

1. The same digest `99621785815e` keys all three notices: the unit `epic-6` path
   `.ai-aftifacts/planning-artifacts/epics.md`. Keyed by unit, as D10 requires.
2. Case 03 wrote its item on the first claim; the park and the second claim found it, so the inbox kept one
   row and the bell kept one line.
3. Case 02's first home left no `agents/po/inbox.jsonl` and no `registry/doorbell/po.bell` at all: nothing
   was written, not an empty row.
4. Both claims in case 03 issued with the same `sha` and `lab_id lab-1`; the park carried its `reason`.

## Unverified

- No real PO Agent turn ran: the Plan PR that the notice asks for is not observed. Skill text only.

## Cleanup

`stop-harness.sh` after each case: `tmux_stopped=0`, `home_removed=0`, `test ! -e /tmp/cfuat-37` → `0`.
Nothing in the guest was changed, so nothing was restored. The VM was running before this run and is left
running; its lifecycle belongs to the leader.
