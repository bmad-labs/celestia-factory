# Story 4.2 UAT run 2026-11-03-09

The six Story 4.2 cases, run in order 01 → 06 on the Tart VM `factory-lab`. Every case ran as written:
only `PROJECT_ROOT` and `RUN_DIR` were substituted. One case may not be judged on its commands alone
(TC-4.2-04, see Failures); a supplementary probe is recorded beside it and is not part of its verdict.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab`, `admin@192.168.64.50`, macOS 15.7.7, `hw.model` `VirtualMac2,1` |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `8335883ae6a30d854e44924e276a7307b3a9a355`, 24 modified files not committed |
| Sync point | the host working tree. `rsync -rcn --delete` from host to guest (excluding `.git`, `_input`, caches) reports no content difference, only skipped symlinks |
| Guest toolchain | `uv 0.12.22`, `tmux 3.7c`, `node v26.10.0`, `python3 3.14.8`, `git 2.39.5` |
| Run folder | guest `/tmp/cfuat-run/2026-11-03-09` → host `tests/uat/run/2026-11-03-09/evidence` |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in every Given, `stop-harness.sh` in every Cleanup |
| VM at the end | running, as told. The harness is stopped: `/tmp/cfuat-37` is gone and the private tmux server is down |

Method note: a case's Given and When must run in **one** shell process. The claim binds its caller to the
session registered with `SESSION_PID=$$` (`env.sh:16`, `write-session.py:13`), so a two-shell split answers
`CF207`. Each case ran as one `bash` process: Given, its checks, When, its checks, Cleanup.

## Result

| Case | Result | The one observation that decided it | Evidence files |
| --- | --- | --- | --- |
| TC-4.2-01 | PASS | The claim answered `ok CF000` and `state.jsonl` held one `run.state-changed delivery-manager None claimed lab-1 True 0 0` — 8/8 checks | `evidence/tc-4201-console.txt`, `tc-4201-claim.json`, `tc-4201-fields.txt`, `tc-4201-state.jsonl`, `tc-4201-staging-sha.txt`, `tc-4201-harness.txt`, `tc-4201-session.txt` |
| TC-4.2-02 | PASS | `4-9` answered `refused CF411` with `factory-plan.yaml` in the message, no `runs/4-9/`, no record naming it — 5/5 checks | `evidence/tc-4202-console.txt`, `tc-4202-claim.json`, `tc-4202-runs.txt`, `tc-4202-harness.txt`, `tc-4202-session.txt` |
| TC-4.2-03 | PASS | Four refusals `CF413`, each naming the failed check (`approved_by`, `4-1`, `4-3`, `lab-2`), and the Story log still held its one seeded `parked` move — 7/7 checks | `evidence/tc-4203-console.txt`, `tc-4203-checks.txt`, `tc-4203-approved-by.json`, `tc-4203-dependency.json`, `tc-4203-touches.json`, `tc-4203-held.json` |
| TC-4.2-04 | FAIL | `celestia pause` answered `Your Role cannot use this command` (exit 3) and wrote no `control.json`, so the paused claim was answered `ok` and wrote a record — 3/9 checks. Product matches the design; the case pauses from inside the Agent session it registered | `evidence/tc-4204-console.txt`, `tc-4204-pause.txt`, `tc-4204-claim-paused.json`, `tc-4204-state-after-paused.txt`, `tc-4204-resume.txt`, `tc-4204-claim-resumed.json`, probe: `tc-4204probe-verify.txt` (8/8) |
| TC-4.2-05 | PASS | The day at 23/25 answered `refused CF408`, the window at `used_pct` 95 answered `refused CF409`, and neither wrote `runs/4-2/state.jsonl` — 8/8 checks | `evidence/tc-4205-console.txt`, `tc-4205-budget-read.json`, `tc-4205-claim-budget.json`, `tc-4205-window-read.json`, `tc-4205-claim-window.json`, `tc-4205-state-after-budget.txt`, `tc-4205-state-after-window.txt` |
| TC-4.2-06 | FAIL | The Dev claim was `CF303` and `merged` → `claimed` was `CF302`, but the board write answered `accepted` with `code CF502` and wrote `request.refused`: the harness `gh` stand-in crashed on the real `--single-select-option-id` flag. 6/10 checks | `evidence/tc-4206-console.txt`, `tc-4206-claim-dev.json`, `tc-4206-claim-merged.json`, `tc-4206-board.json`, `tc-4206-requests-raw.jsonl`, `tc-4206-board-state-raw.json`, `tc-4206-item-edit.jsonl`, `tc-4206-state-lines.txt`, `pass1-*` (first run, same result) |

Counts: 4 PASS, 2 FAIL, 0 BLOCKED. 47 checks ran: 37 PASS, 10 FAIL. Both failures are in the test
material, not in the Factory. No product defect was found.

## Failures

### TC-4.2-04 — the pause is refused because the case pauses from inside the Agent session

Failing command, from the case's own Given:

```bash
celestia pause > "$RUN_DIR/evidence/tc-4204-pause.txt" 2>&1
```

Observed (`evidence/tc-4204-pause.txt`, quoted in `tc-4204-console.txt`):

```
Your Role cannot use this command
```

`celestia resume` in the same case reported `resume-exit=3`. No `control.json` existed, because the runner
never paused: `cp: /tmp/cfuat-37/home/gate/state/.factory/control.json: No such file or directory`. The next
lines followed from that:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id": "...", "from": null, "to": "claimed"}}
state-exit=0
Your Role cannot use this command
resume-exit=3
{"status": "refused", "code": "CF302", "message": "This state change is not allowed from the current state"}
```

Six assertions failed: `CHECK 3 FAIL expected=[1] actual=[]` (control paused), `CHECK 1 FAIL
expected=[refused CF410] actual=[ok CF000]` (paused claim), `state-exit=1` vs `0`, `resume-exit=0` vs
none, the resumed control file, and the resumed claim (`KeyError: 'data'`).

Why the product is right:

- `designs/03-ingress-api/rpc/control.pause.md:8` — `| Called by | user |`.
- `designs/03-ingress-api/rpc/control.pause.md:40` — `CF201 ROLE_NOT_ALLOWED`, "Called from inside an Agent
  session: only the User controls the Factory". `control.resume.md:8` and `:40` say the same.
- `runtime/celestia/shared/transports/rpc/rpc_server.py:199` — `_refusal` returns `ROLE_NOT_ALLOWED` for
  every `control.*` call that is not from the User.

The case registers its shell as `delivery-manager` (`write-session.py delivery-manager delivery-manager
"Domain Keeper"`, needed for the claim) and then runs `celestia pause` from that same shell. One pid cannot
be both the Agent and the User. The case needs two callers: pause and resume from a shell that is not inside
a registered session.

Supplementary probe, not part of the verdict: the same steps with `celestia pause` and `celestia resume`
sent from a second SSH connection (the User, outside every session). Every assertion of the case then holds
— `evidence/tc-4204probe-verify.txt` 8/8 PASS: `pause-exit=0`, control `"paused": true`, claim `refused
CF410`, `state-exit=1`, `resume-exit=0`, control `"paused": false`, claim `ok None claimed`, one record
`1 delivery-manager lab-1 claimed`.

### TC-4.2-06 — a `wc` format assertion, and the `gh` stand-in cannot take the real flag

Two separate causes.

**1. `wc -l` pads its output.** Failing command from the case's When:

```bash
wc -l < "$FACTORY/runs/4-2/state.jsonl" > "$RUN_DIR/evidence/tc-4206-state-lines.txt"
```

Observed (`evidence/tc-4206-state-lines.txt` copied verbatim, check line in `tc-4206-console.txt`):

```
CHECK 3 FAIL expected=[1] actual=[       1]
```

BSD `wc` pads to a column width. The log does hold one line; the assertion compares formatted output with
`1`. Not a product defect.

**2. The `gh` stand-in rejects `--single-select-option-id`.** Failing command from the case's When:

```bash
celestia board status <<'JSON' > "$RUN_DIR/evidence/tc-4206-board.json" 2>&1
{"request_id": "delivery-manager:board:4-2:done", "story_id": "4-2", "board_status": "Done"}
JSON
```

Observed (`evidence/tc-4206-board.json`):

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"request_record_id": "01a1a0ff-b6b5-73f6-a1ed-edcdb45f1738", "state": "accepted", "code": "CF502"}}
```

`data` carries no `outcome`, so `CHECK 4 FAIL expected=[accepted | Story 4-2 is Done on the board]
actual=[]`. `evidence/tc-4206-requests.jsonl` (the `request.done` grep) is empty, so `CHECK 5` failed, and
the board item kept empty `fields`, so `CHECK 6` failed.

The runner wrote `request.refused` with the reason. `evidence/tc-4206-requests-raw.jsonl`, second line:

```
"code":"CF502","message":"gh project: Traceback (most recent call last):\n  File \"/Users/admin/celestia-factory/tests/uat/harness/story-3-7/fake-gh.py\", line 253, in <module>\n ... line 152, in _board_answer\n    item[\"fields\"][field_id] = flag(rest, \"--text\")\n ... ValueError: list.index(x): x not in list"
```

`tests/uat/harness/story-3-7/fake-gh.py:149-152` handles `item-edit` through `--number` and `--text` only.
The runner sent the flag real `gh` uses, `--single-select-option-id PVTSS_done`
(`evidence/tc-4206-item-edit.jsonl`, `CHECK 7 PASS`), so the stand-in raised `ValueError`, exited non-zero,
and the Factory answered `CF502 GITHUB_REJECTED`. The Factory side of the exchange is correct; the stand-in
is not. `CF502` is `failed`, not a board write, so the missing `outcome` and the missing `request.done`
follow from it. `TC-4.2-06` cannot pass until `fake-gh.py` stores the `--single-select-option-id` value.

## What passed, in one line each

- `can_claim` reads the plan first (`CF411`), then four readiness checks (`CF413`), then the pause (`CF410`),
  then the two 90 % guards (`CF408`, `CF409`) — 01, 02, 03, 05 hold, and the probe of 04 holds.
- A claimed Story gets one `run.state-changed` with the `origin/staging` SHA and both counters at 0 (01).
- `Run.move` refuses the wrong writer (`CF303`) and a move the canon table lacks (`CF302`), writing nothing
  (06, checks 1-3).
