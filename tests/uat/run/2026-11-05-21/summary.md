# Run 2026-11-05-21 — TC-5.9-03

**Case**: `tests/uat/testcases/TC-5.9-03-the-fix-merge-names-the-fix-story.md`
**Case sha256**: `53e0af20…` — same on host and guest. The dispatch note said `86dc4a95…`; that hash is stale. The file was not edited.
**Environment**: VM `factory-lab` at 192.168.64.50 (`tart-box: factory-lab is running (pid 74908)`), harness `story-3-7`, scratch home `/tmp/cfuat-37/home`.
**Paths**: `PROJECT_ROOT=/Users/admin/celestia-factory`, `RUN_DIR=/Users/admin/uat-5921/tc-5903`.
**Verdict**: **PASS**

## Preconditions

| Precondition | Observed |
| --- | --- |
| VM running | `tart-box: factory-lab is running (pid 74908)` |
| No scratch home yet | `test ! -e /tmp/cfuat-37` printed `0` |

## Execution

Both `bash` blocks ran in order from `/Users/admin/uat-5921/run-5903.sh`, one `bash` process. `SCRIPT_EXIT=0`. No command was changed.

Fix tip pushed to the stand-in `origin` `staging`: `513687f8be6b33a2bbcae5ad3e82eacee086e2d3`.

## Checks

| # | Check | Expected | Observed |
| --- | --- | --- | --- |
| 1 | `deployed_exit=0` in harness log | 1 | 1 |
| 2 | `socket_exit=0` in restart log | 1 | 1 |
| 3 | `silver` drop count in `grades/readiness.jsonl` | 1 | 1 |
| 4 | DM inbox holds the drop notice `runner:readiness-drop:222222222222` | 1 | 1 |
| 5 | `records 3` after `celestia records tail` | 1 | 1 |
| 6 | `trigger start grade gold` | 1 | 1 |
| 7 | `trigger merge grade silver` | 1 | 1 |
| 8 | `trigger merge grade gold` | 1 | 1 |
| 9 | `previous silver` | 1 | 1 |
| 10 | `merge_pr 63` | 1 | 1 |
| 11 | `fix_story_id 12-7` | 1 | 1 |
| 12 | `failed none` | 1 | 1 |

## Observed rise record

Third record in `grades/readiness.jsonl`, written by `celestia records tail --record readiness --n 3`:

```json
{"id":"01a1ac60-442f-7145-b845-20c04e80cd97","time":"2026-11-05T15:42:32.495Z",
 "agent":"runner","kind":"grade.readiness","request_id":"runner:readiness:merge:513687f8be6b",
 "sha":"513687f8be6b33a2bbcae5ad3e82eacee086e2d3","grade":"gold","trigger":"merge",
 "failed_checks":[],"previous":"silver","merge_pr":63,"fix_story_id":"12-7"}
```

The `fix_story_id` matches `story_id` of the merged run record at `runs/12-7/state.jsonl` (`"pr": 63`, same `sha`). The runner read it: `gh-calls.jsonl` shows `commits/513687f8…/pulls` and `commits/513687f8…/check-runs` on the loop tick.

## Evidence

`evidence/tc-5903-harness.txt`, `tc-5903-restart.txt`, `tc-5903-session.txt`, `tc-5903-tip.txt`, `tc-5903-readiness.json`, `tc-5903-fields.txt`, `gh-calls.jsonl`, `runner.log`.

## Cleanup

`stop-harness.sh` printed `tmux_stopped=0`, `home_removed=0`. `/tmp/cfuat-37/scratch-5903` removed.
