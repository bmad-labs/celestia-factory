# Story 4.9 UAT run 2026-11-04-11

Park a waiting Story and pull the next. Five cases, run in order, one harness home each.

## Environment

| Fact | Value |
| --- | --- |
| Guest | `factory-lab`, macOS 15.7.7 (24G720), arm64, `Manageds-Virtual-Machine.local`, user `admin` |
| Checkout | `/Users/admin/celestia-factory` (rsync copy; `.git` excluded) |
| `PROJECT_ROOT` | `/Users/admin/celestia-factory` |
| `RUN_DIR` | `/tmp/cfuat-run/2026-11-04-11` |
| Host SHA | `0580363a1616c6c87a388e7156ec25e08296fc77` — "merge: Story 4.8, Lab loops, replan and rescue" |
| Sync point | host working tree **with the uncommitted Story 4.9 changes** (not the bare SHA). `shasum -a 256` matched host and guest for `runtime/celestia/apps/runner_app.py`, `modules/delivery/usecases/park_story_usecase.py`, `modules/story/usecases/set_run_state_usecase.py`, `shared/domain/rules/can_claim.py`, `tests/uat/harness/story-3-7/env.sh` before case 01 |
| Mode | headless. No desktop step: every assertion reads a record, a file, a tmux list or a CLI answer |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, rebuilt `fresh` for each case |

## Results

| Case | Result | Checks | Evidence | Notes |
| --- | --- | --- | --- | --- |
| TC-4.9-01 A park keeps the worktree, ends the Dev session | PASS | 7/7 | `evidence/tc-4901-*` | `building → parked` with `lab_loop` 0, `parked: true` on the same branch and head, one `session.ended` `story-end` |
| TC-4.9-02 Two parked Stories refuse the third claim | PASS | 4/5 | `evidence/tc-4902-*` | Product behaviour exact: `at-cap 3 CF413 True True True 0`, `resume 0 parked claimed 2`. One Given check is malformed in the case file (see Failures) |
| TC-4.9-03 The Lab claims the next Story after a park | PASS | 7/7 | `evidence/tc-4903-*` | `lab-1-dev` session names `4-10`, window runs in `work/lab-1/story-4-10`, parked worktree still on `story/4-9-park` |
| TC-4.9-04 The resume reuses the worktree by spec path | PASS | 7/7 | `evidence/tc-4904-*` | `parked → claimed` keeps `lab_loop` 0, entry loses `parked`, window in the same worktree, prompt names `spec-4-9-park.md` |
| TC-4.9-05 A parked Story keeps its Lab open | PASS | 6/7 | `evidence/tc-4905-*` | `lab-destroy` answers `accepted CF405`, `request.refused` `CF405`, no `lab.destroyed`, folder stays. One Given check is malformed in the case file (see Failures) |

Counts: 5 cases run, 5 PASS on product behaviour, 0 product defects, 2 case defects, 0 BLOCKED.

## Failures

No product defect. Two case files carry a Given check that cannot pass, because a `parked`
`run.state-changed` record carries no `lab_id`. The product's own park writer omits it too
(`evidence/tc-4901-state.jsonl` line 3: the record ends
`"to":"parked","lab_loop":0,"review_cycle":0,"reason":"Escalation 12 waits for the User"`), so the
check fails against any correct implementation.

### TC-4.9-02 — Given check "lab-1 holds two parked Stories"

Command (verbatim from the case, run for Story `4-7` and again for `4-8`):

```bash
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"], rows[-1]["lab_id"])' "$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"
```

Observed (`evidence/tc-4902-harness.txt` and the case run log):

```
G2a=Traceback (most recent call last):
  File "<string>", line 1, in <module>
    import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"], rows[-1]["lab_id"])
                                                                                            ~~~~~~~~^^^^^^^^^^
KeyError: 'lab_id'
```

Cause: the Given seeds the `parked` row without `lab_id` (case lines 96-99); only the `claimed`
row carries it. Intent verified another way: `evidence/tc-4902-given-intent.txt` shows
`4-7 newest_to=parked claimed_lab=lab-1 lab_loop=1`, and the refused claim itself names the Lab and
the count — `at-cap 3 CF413 True True True 0` in `evidence/tc-4902-checks.txt` (the three `True`s
are `lab-1` in the message, `2 parked Stories` in the message, `resume` in the message).

### TC-4.9-05 — Given check "Story 4-9's newest state is parked in Lab 1"

Command (verbatim from the case):

```bash
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readlines()[-1]); print(r["to"], r["lab_id"])' "$RUN_DIR/evidence/tc-4905-run-state.jsonl"
```

Observed:

```
G2=Traceback (most recent call last):
  File "<string>", line 1, in <module>
    import json,sys; r=json.loads(open(sys.argv[1]).readlines()[-1]); print(r["to"], r["lab_id"])
                                                                                     ~^^^^^^^^^^
KeyError: 'lab_id'
```

Cause: same shape. The Given seeds the `parked` row without `lab_id` (case lines 63-65). Intent
verified another way: `evidence/tc-4905-run-state.jsonl` line 2 reads
`"story_id": "4-9", "from": "building", "to": "parked", "lab_loop": 0`, and the refusal message in
`evidence/tc-4905-requests.jsonl` reads
`"The Lab still holds an active or parked Story"` for `"lab_id":"lab-1"`.

Both need the case fix: either seed `lab_id` on the `parked` row, or read `rows[0]["lab_id"]`.
Not edited here — this run does not change case files.

## Run notes

- First attempt at TC-4.9-01 answered `CF207` ("This process is not inside a session the Factory
  runner started"). Cause: the Given and the When were run in two shells, so `SESSION_PID=$$` from
  `env.sh` no longer matched the shell registered as `delivery-manager`. The case is written for one
  shell; every case then ran Given, its Given checks and its When in one `bash` process. The CF207
  attempt appended nothing (refused before the write).
- TC-4.9-01 waited the real stop window: the `session.ended` `story-end` record arrived about 10 s
  after the park (`time` `2026-11-04T02:18:01.395Z` in
  `evidence/tc-4901-session-records.jsonl`), well inside the 48 × 5 s loop.
- Cleanup ran after every case, pass or not: `stop-harness.sh` printed `tmux_stopped=0` and
  `home_removed=0`, `/tmp/cfuat-37` was gone, and `tmux -L celestia ls` found no server.
- A runner for the guest's scratch product repo was already up before this run (pid 425, started
  `Wed 4 Nov 01:54:03 2026`, `--home /Users/admin/.celestia/bmad-labs-celestia-factory-test`). It
  belongs to the guest baseline, not to these cases, and was left running.
- The VM was left running, as instructed.
