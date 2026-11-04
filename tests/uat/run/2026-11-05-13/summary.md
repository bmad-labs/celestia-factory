# UAT run 2026-11-05-13 — TC-5.7-02 rerun

One case, TC-5.7-02, rerun after its material was corrected, on the Tart VM. Headless
(`tart-box start`); no `cua-vm` call, no desktop step, no real Claude turn. The other four Story 5.7
results carry from run `tests/uat/run/2026-11-05-12/`.

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, `192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, user `admin` |
| Guest checkout | `/Users/admin/celestia-factory` (no `.git`: the rsync excludes it; `PROJECT_ROOT` was exported by hand) |
| Host repo | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `f222a0881e10d15e1ca9dbc5d699fda2d29a4bd5` |
| Sync point | host working tree, not HEAD: 39 changed paths (25 modified, 14 untracked) sat on top of `f222a08`; `rsync -a --delete` (excludes `.git`, `_input`, caches, `.factory-runtime`) ran before the case, and an `rsync --dry-run --itemize-changes` before the run listed no difference |
| Case material | `TC-5.7-02-a-harmless-staging-move-still-merges.md`, sha256 `e13d1d3af798fdd6704fc5e42c6e510f3a4bf3ec` on host and guest |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, scratch origin `/tmp/cfuat-37/origin.git` |
| Mode | headless; `cua-vm` not used |
| Runner | one bash process for the whole case, so `SESSION_PID` (`$$`, 14066) is the pid `write-session.py` registered |

## Result

| TC | Result | Cause of the failure |
| --- | --- | --- |
| TC-5.7-01 | PASS (run `2026-11-05-12`) | — (9/9 checks) |
| TC-5.7-02 | PASS (this run) | — (5/5 checks) |
| TC-5.7-03 | PASS (run `2026-11-05-12`) | — (6/6 checks) |
| TC-5.7-04 | PASS (run `2026-11-05-12`) | — (5/5 checks) |
| TC-5.7-05 | PASS (run `2026-11-05-12`) | — (10/10 checks) |

Counts for Story 5.7: 5 PASS, 0 FAIL. No product defect found.

### TC-5.7-02 checks, this run

| Check | Observed | Evidence |
| --- | --- | --- |
| `staging` holds both moves, no product file | `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, `docs/wiki/Home.md` | `evidence/tc-5702-staging-diff.txt` |
| Request accepted and merged | `ok PR 51 squash-merged to staging at f094dbd26585` | `evidence/tc-5702-merge.json`, `evidence/tc-5702-outcome.txt` |
| No refusal names `CF402` | `codes []`, `messages []` | `evidence/tc-5702-refusal.txt`, `evidence/tc-5702-codes.txt` |
| Exactly one merge ran | `merges 1` | `evidence/tc-5702-merges.txt` |
| Run reads `merging merged` | `('merging', 'merged')` | `evidence/tc-5702-state.jsonl`, `evidence/tc-5702-state.txt` |

The graded SHA is `f094dbd265856a44675d7736238cef8dd9276727`. AD-16 step 2 put one status-only commit
on top of it, head `0ce2063709551baef8f61651eeb9ce5b529f2a9e`, and `gh pr merge` matched that head
(`evidence/gh-calls.jsonl`, `--match-head-commit 0ce206370955…`); the reported outcome names the graded
SHA. `evidence/runner.log` holds one board-cache warning only (`Story 5-7: the board cache holds no
item; the merge continues`), which no check depends on.

## Cleanup

`/tmp/cfuat-37` removed, the private tmux server `-L celestia` gone, no `cfuat-37` process left. The guest
still runs the unrelated scratch-product runner for `bmad-labs/celestia-factory-test` (pids 425, 639,
home `~/.celestia/bmad-labs-celestia-factory-test`); it predates this run and was not touched. The VM was
not stopped.
