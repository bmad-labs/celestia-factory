# UAT run 2026-11-05-15 — Story 5.8, the four corrected cases

Story 5.8 (Silver PRs wait for the User) on the Tart VM. Headless (`tart-box start`); no `cua-vm` call,
no desktop step, no real Claude turn. Cases ran in order. Each case ran in one bash process, so
`SESSION_PID` (`$$`) is the pid `write-session.py` registered (AD-2). Each case started with its own
`start-harness.sh fresh` and ended with its own cleanup, pass or fail.

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, `192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, user `admin` |
| Guest checkout | `/Users/admin/celestia-factory` (no `.git`: the rsync excludes it; `PROJECT_ROOT` exported by hand) |
| Host repo | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `e9465eaf244d48a679152252b3c6c1b0e89df4a2` |
| Sync point | host working tree, not HEAD: 36 changed paths sat on top of `e9465ea`; `rsync -a --delete` (excludes `.git`, `_input`, caches, `.factory-runtime`) ran before the run, and `rsync -a --delete --dry-run --itemize-changes` before the first case listed no difference |
| Case material | sha256 `026054ff…` (01), `78ab3442…` (02), `4fe240b1…` (03), `d09068aa…` (04); identical on host and guest |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, scratch origin `/tmp/cfuat-37/origin.git` |
| Mode | headless; `cua-vm` not used |
| Runner | one bash process per case, stdin `/dev/null` |

## Result

| TC | Result | Checks | Cause of the failure |
| --- | --- | --- | --- |
| TC-5.8-01 | PASS | 10/10 | — |
| TC-5.8-02 | PASS | 9/9 | — |
| TC-5.8-03 | FAIL | 7/9 | case material: the Given's restart waits for a 60 s loop tick before the Given ends, so the "no `user-review` item yet" check runs after the item exists; and the cursor verify greps `"pr": 51` against a Python repr that prints `'pr': 51` |
| TC-5.8-04 | PASS | 11/11 | — |
| TC-5.8-05 | PASS | 9/9 | carried from run `2026-11-05-14`, not rerun |

Counts for this run: 3 PASS, 1 FAIL, 37/39 checks. **No product defect found.** Both TC-5.8-03 failures
are in the case's own material; the product produced the one `user-review` item with the right author,
state, id and ref, and never raised a second one.

## Failures

### TC-5.8-03 — the Given's "no `user-review` item yet" check runs after the first 60 s loop

The case's Given `**And**` line, run immediately after the Given block:

```
$ python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("item") == "user-review"))' "$FACTORY/agents/delivery-manager/inbox.jsonl"
1
```

The case expects `0`. The capture is `evidence/tc-5803-before.txt`, which reads `user-review-before 1`.

Cause: the Given ends with `start-harness.sh` (no `fresh`). That script's warm-up waits for
`cursor_exit=0`, and the seed's `github-watch.json` has no `main_sha`, so the wait ends only after the
first loop tick writes it — 60 s after the process starts. The same tick reads the seeded review and
writes the item. `evidence/tc-5803-restart.txt` reads `cursor_exit=0`, and `evidence/runner-5803.log`
opens at `2026-11-05 02:26:52` with the item's tick at `02:27:52`. The Given cannot end before that
tick, so the "yet" state is not observable in this order.

The product behaviour the case proves still holds:

```
$ cat evidence/tc-5803-items.txt
user-review 1
to delivery-manager
kind inbox.item item user-review
summary The User's review PRR_kwDOUAT518 on Silver PR #51 is APPROVED. Read that review, then record the decision.
ref https://github.com/acme/uat37/pull/51
```

and the second loop raised no second item (`evidence/tc-5803-count-again.txt` reads `1`).

### TC-5.8-03 — the cursor verify greps JSON quotes in a Python repr

```
$ grep -c '"pr": 51' "$RUN_DIR/evidence/tc-5803-cursor.txt"
0
```

The case expects `1`. The file reads:

```
$ cat evidence/tc-5803-cursor.txt
[{'pr': 51, 'seen_until': '2026-11-05T02:27:52Z'}]
```

The case writes that file with `print(json.load(open(...))["silver_prs"])`, which prints a Python repr
with single quotes. The cursor does name PR 51; the grep pattern cannot match the repr.

## Notes

- `evidence/runner.log` and `evidence/gh-calls.jsonl` hold the last case's files (TC-5.8-04).
  `evidence/runner-5802.log`, `runner-5803.log` and `runner-5804.log` are per-case archives.
  `evidence/gh-calls.jsonl.<timestamp>.prev` are the earlier cases' stand-in call logs.
- TC-5.8-03's runner log holds 11 `delivery-manager: wake w-1 reached no rung` warnings. The harness
  registers the DM with `write-session.py` and gives it no tmux pane, so every wake attempt finds no
  rung. No case asserts a wake, and this is the headless harness, not a product defect for Story 5.8.
- The two `runner_app.py` processes that remain in the guest belong to the guest's installed product
  (`dev.celestia.bmad-labs-celestia-factory-test.runner`, `--home /Users/admin/.celestia/…`,
  elapsed 2 h 22 min at first check). They predate this run and do not use `/tmp/cfuat-37`.
- No harness runner, no `tmux -L celestia` server and no `/tmp/cfuat-37` remain. The VM was left
  running, as instructed.
