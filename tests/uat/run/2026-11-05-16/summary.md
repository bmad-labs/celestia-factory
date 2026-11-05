# UAT run 2026-11-05-16 — Story 5.8, TC-5.8-03 rerun after the material correction

Story 5.8 (Silver PRs wait for the User) on the Tart VM. Headless (`tart-box start`); no `cua-vm` call,
no desktop step, no real Claude turn. Only TC-5.8-03 ran in this run: the other four results are carried
from the runs named in the table.

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, `192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, user `admin` |
| Guest checkout | `/Users/admin/celestia-factory` (no `.git`: the rsync excludes it; `PROJECT_ROOT` and `RUN_DIR` exported by hand) |
| Host repo | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `e9465eaf244d48a679152252b3c6c1b0e89df4a2` |
| Sync point | host working tree, not HEAD: 37 changed paths sat on top of `e9465ea`; `rsync -a --delete` (excludes `.git`, `_input`, caches, `.factory-runtime`) ran before the run, and `rsync -a --delete --dry-run --itemize-changes` after it listed only this run's evidence folder |
| Case material | TC-5.8-03 sha256 `d4e601bcd225…`, identical on host and guest; the two changed source files (`watch_github_usecase.py` `114d6e52…`, `github_watch.py` `7203f754…`) are identical too |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, scratch origin `/tmp/cfuat-37/origin.git` |
| Mode | headless; `cua-vm` not used |
| Runner | one bash process for the whole case, so `SESSION_PID` (`$$`) is the pid `write-session.py` registered |

## Result

| TC | Result | Checks | Run |
| --- | --- | --- | --- |
| TC-5.8-01 | PASS | 10/10 | carried from `tests/uat/run/2026-11-05-15/` |
| TC-5.8-02 | PASS | 9/9 | carried from `tests/uat/run/2026-11-05-15/` |
| TC-5.8-03 | PASS | 9/9 | this run |
| TC-5.8-04 | PASS | 11/11 | carried from `tests/uat/run/2026-11-05-15/` |
| TC-5.8-05 | PASS | 9/9 | carried from `tests/uat/run/2026-11-05-14/` |

Counts: 5 PASS, 50/50 checks. **No product defect found.**

## TC-5.8-03 checks

The nine assertions, all from `evidence/tc-5803-checks.txt`:

| # | Assertion | Evidence file | Value |
| --- | --- | --- | --- |
| 1 | the runner deployed (`deployed_exit=0`) | `tc-5803-harness.txt` | 1, expect 1 |
| 2 | no `user-review` item in the DM inbox before the restart | `tc-5803-before.txt` | `0`, expect `0` |
| 3 | one `user-review` item after one loop | `tc-5803-items.txt` | `user-review 1` |
| 4 | the item is written to the DM | `tc-5803-items.txt` | `to delivery-manager`, 1 |
| 5 | the item names the review state | `tc-5803-items.txt` | `APPROVED`, 1 |
| 6 | the item names the review id | `tc-5803-items.txt` | `PRR_kwDOUAT518`, 1 |
| 7 | the item points at the PR | `tc-5803-items.txt` | `ref https://github.com/acme/uat37/pull/51`, 1 |
| 8 | the second loop writes no second item | `tc-5803-count-again.txt` | `1` |
| 9 | the cursor names PR 51 | `tc-5803-cursor.txt` | `[{"pr": 51, "seen_until": "2026-11-05T02:40:59Z"}]`, grep 1 |

The item the DM received:

```
user-review 1
to delivery-manager
kind inbox.item item user-review
summary The User's review PRR_kwDOUAT518 on Silver PR #51 is APPROVED. Read that review, then record the decision.
ref https://github.com/acme/uat37/pull/51
```

The stand-in's call log (`evidence/gh-calls-5803.jsonl`) shows the loop read PR 51 twice and nothing more:

```
{"argv": ["pr", "view", "51", "--json", "reviews", "--repo", "acme/uat37"], ..., "time": 1793846459.206252}
{"argv": ["pr", "view", "51", "--json", "reviews", "--repo", "acme/uat37"], ..., "time": 1793846519.524849}
```

The first read is the tick at `02:40:59`, the second the tick at `02:41:59`; the inbox count stays 1, so the
cursor read at the first tick is what keeps the second from writing. `runner-5803.log` opens at
`02:35:54` with the restarted process and the item's wake at `02:40:59`.

## Failures

None.

## Notes

- `evidence/tc-5803-before.txt` reads `0`, so the "before the restart" state is now observable: the seed and
  the count happen between two 60 s ticks, and the restart follows. The restarted process reads the seeded
  records from disk through `registry/write-journal.txt`, and its first tick is the one that writes the item.
- `evidence/runner-5803.log` holds 11 `delivery-manager: wake w-1 reached no rung` warnings. The harness
  registers the DM with `write-session.py` and gives it no tmux pane, so every wake attempt finds no rung.
  No case asserts a wake, and this is the headless harness, not a product defect for Story 5.8.
- The two `runner_app.py` processes that remain in the guest belong to the guest's installed product
  (`--home /Users/admin/.celestia/bmad-labs-celestia-factory-test`). They predate this run and do not use
  `/tmp/cfuat-37`.
- No harness runner, no `tmux -L celestia` server and no `/tmp/cfuat-37` remain (`tc-5803-checks.txt`:
  `cleanup_exit=0 scratchGone=0`; `tc-5803-after.txt`: `noRunnerLeft=1`). The VM was left running.
