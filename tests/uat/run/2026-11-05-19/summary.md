# UAT run 2026-11-05-19 — Story 5.9, cases 02–04

VM `factory-lab`, guest checkout `/Users/admin/celestia-factory`. Case files and harness shasums on the
guest matched the host before the run. Run dirs: `/Users/admin/uat-5919/case-0{2,3,4}`. Each case ran its
bash blocks in order in one shell; `start-harness.sh fresh` and `env.sh` ran from the case's own Given
block, `stop-harness.sh` after. The VM was stopped after the run (`tart-box status`: `factory-lab is off`).

| Case | Verdict | Checks and observed values | Evidence |
| --- | --- | --- | --- |
| TC-5.9-02 | PASS 11/11 | deployed=1, socket=1, `grade silver`=1, `previous gold`=1, `merge_pr 62`=1, `failed holdouts-on-staging`=1, `notice 1`=1, `to delivery-manager`=1, drop phrase=1, fix-ask phrase=1, inbox `ref` matches grade id=1 | `evidence/tc-5902-{fields,items,checks,product-readiness,product-inbox}.txt/jsonl` |
| TC-5.9-03 | BLOCKED | deployed=1, socket=1, silver drop on file=1, `trigger merge grade silver`=1, `trigger merge grade gold`=1, `previous silver`=1, `merge_pr 63`=1, `failed none`=1, **`records 3`=0**, **`trigger start grade gold`=0**, **`fix_story_id 5-9-fix`=0** | `evidence/tc-5903-{fields,checks,product-readiness}.txt/jsonl`, `tc-5903-runner.log` |
| TC-5.9-04 | PASS 7/7 | deployed=1, socket=1, first `merge 1`=1, id names tip=1, second `merge 1`=1, `total 2`=1, tip PR lookups=1 | `evidence/tc-5904-{first,again,lookups,checks,product-readiness,pulls-calls}.*` |

## TC-5.9-03 — BLOCKED, two independent causes

1. **Case command wrong.** The `Then` clause `records 3` is verified against
   `celestia records tail --record readiness --n 2`, which returns at most two records.
   Observed `tc-5903-fields.txt:1` `records 2`, so `trigger start grade gold` cannot appear.
   The product log itself holds all three records — `tc-5903-product-readiness.jsonl` has start `gold`,
   drop `silver` (`previous: gold`, `merge_pr: 62`) and rise `gold` (`previous: silver`, `merge_pr: 63`).
   Expected `records 3`, observed `records 2`; the command must be `--n 3`.
2. **Fixture cannot produce `fix_story_id`.** Expected `fix_story_id 5-9-fix`; observed
   `fix_story_id None` (`tc-5903-fields.txt:6`). The seeded drop names `sha` `2222…` but no DM
   `inbox.item` with `request_id runner:readiness-drop:222222222222`. The use case names a fix Story only
   for a drop that asked for one (`_fix_eligible`), and it cannot retry the notice because the seeded SHA
   is not in the repo:
   `tc-5903-runner.log` → `delivery-manager: drop 2222222 is not in f609fc4 history; its notice is not retried`
   then `readiness of f609fc4 is gold; failed checks: none`. No `inbox.jsonl` exists in the DM folder.
   The drop notice is not seeded, so the expectation is unreachable as written.
   Decision needed: AC3 (`epics.md:1658-1660`) names no notice precondition; the code and
   `test_should_name_no_fix_story_when_the_drop_never_asked_for_one` require one.

## Anything unobserved

- TC-5.9-03: the product log was read directly because the case's `--n 2` command cannot show the start record.
- TC-5.9-04: the Given check "no merge grade yet" writes no evidence file. Observed indirectly:
  `tc-5904-product-readiness.jsonl` holds exactly two rows, the seed start `silver` at `09:30:00Z` and
  the merge `gold` at `14:52:23Z`, so only one record existed before the When.
- TC-5.9-04: the stand-in `gh` log also holds one `commits/cc074d1…/pulls` lookup for the setup's
  pre-seed `staging` tip, made by the runner before the case's restart. The case tip's PR was read once,
  which is what the check tests (`tc-5904-lookups.txt` = `1`).
- No desktop step: every observation came from records, the stand-in call log and the CLI.
- First attempt at TC-5.9-02 aborted in its When block because `bash -s` fed the script on stdin and the
  `celestia` call consumed it. The case was re-run from `fresh` with the same script read from a file;
  only that clean run is reported above.

## Host run folder

`tests/uat/run/2026-11-05-19/` — `summary.md`, `extract_blocks.py`, `evidence/` (38 files):
`tc-5902-` checks, console, fields, gh-calls, harness, items, product-inbox, product-readiness,
readiness, restart, runner.log, session, tip; `tc-5903-` checks, console, fields, gh-calls, harness,
product-holdouts, product-readiness, readiness, restart, runner.log, session, tip; `tc-5904-` again,
checks, console, first, gh-calls, harness, lookups, product-readiness, pulls-calls, restart, runner.log,
session, tip.
