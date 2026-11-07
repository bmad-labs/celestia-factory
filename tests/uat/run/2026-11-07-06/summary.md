# UAT run 2026-11-07-06 — Story 6.4, second run of TC-6.4-03 and TC-6.4-04

Branch `feat/6-4-epic-restart`, uncommitted. VM `factory-lab` (macOS 15.7.7), headless boot (`tart-box start`);
no window observation was needed, so `cua-vm` was not enabled. Guest paths are
`/Users/admin/celestia-factory/...`; every `$RUN_DIR` below is a folder of this run. The host tree was synced
with the `AGENTS.md` §15 `rsync` command before the first case.

This run re-tests the two cases that were BLOCKED in run `2026-11-07-05`. The four case defects listed there
are already repaired in the case files: `celestia final-save --json`, the Term Set name `Neuvillette`,
`grep -c ... || true`, and the park through `celestia run set`.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-6.4-03 | PASS | 10/10 verify lines match. Each Role ended `epic-restart` with its save; each came back on a new session id with `resumed: false`, no `--resume`, and its Role skill prompt. |
| TC-6.4-04 | BLOCKED | 12 of 13 verify lines match in two runs (`tc-6404`, `tc-6404b`). Line 231 fails as written: it greps `"to": "parked"`, and the runner writes compact JSON, `"to":"parked"`. The park itself succeeded and the restart landed. Case repair needed; no patch made. |

## Case detail

Each case ran from its own `caseNN.sh`: the case's fenced blocks and verify commands in file order, verbatim,
plus the guest `PATH` and the `RUN_DIR`/`PROJECT_ROOT` prefix the test plan exports. Each script ran detached
through `run-case.sh`, because the case's own `sleep 3600 &` stand-ins would hold an attached `ssh` channel.

### TC-6.4-03 — both sessions come back fresh (PASS)

Launch lines from `registry/claude-argv.jsonl` (`tc-6403-claude-argv.jsonl`):

```
{"argv": ["--session-id", "409ae3bc-e404-4cf8-a095-55a89712d29b", "--name", "Domain Keeper", ...,
          "Load the factory-delivery-manager skill and follow its boot read order."]}
{"argv": ["--session-id", "225edc34-8295-4cd4-877b-f26b3fbff77e", "--name", "Neuvillette", ...,
          "Load the factory-review-lead skill and follow its boot read order."]}
```

Session records (`tc-6403-dm-sessions.jsonl`, `tc-6403-lead-sessions.jsonl`):

```
dm   session.ended   1b6fc6f5-db4d-5ef9-95df-a6ec0dcc5392  epic-restart  final_save=True
dm   session.started 409ae3bc-e404-4cf8-a095-55a89712d29b  resumed=False display_name=Domain Keeper
lead session.ended   11cfb155-3691-5d00-a866-c1d31ee4eea6  epic-restart  final_save=True
lead session.started 225edc34-8295-4cd4-877b-f26b3fbff77e  resumed=False display_name=Neuvillette
```

`registry/sessions.json` before (`tc-6403-old-registry.json`) holds the two ids above with the case's invented
`Ashblade`; after (`tc-6403-new-registry.json`) holds only the two new ids, the Review Lead named
`Neuvillette`, both `status: starting`. Each save answer is
`{"status": "ok", "code": "CF000", "message": "Done", "data": {"acknowledged": true}}`.

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| 119 | `grep -c 'socket_exit=0' ...restart.txt` | `1` | `1` |
| 120 | `grep -c 'registered ...' dm/lead-session.txt` | `1`, `1` | `1`, `1` |
| 121 | `test ! -e .../claude-argv.jsonl; echo $?` | `0` | `0` |
| 165 | save answer `data.acknowledged` (dm, lead) | `True`, `True` | `True`, `True` |
| 166 | `^ended <role> 1 epic-restart True$` | `1`, `1` | `1`, `1` |
| 167 | `^launch Domain Keeper --session-id$`, `^launch Neuvillette --session-id$` | `1`, `1` | `1`, `1` |
| 168 | `grep -c -- '--resume' ... \|\| true` | `0` | `0`, exit 0 |
| 169 | both `^prompt Load the factory-<role> skill ...$` | `1`, `1` | `1`, `1` |
| 170 | `^old_sessions 0$` | `1` | `1` |
| 171 | `^stop_present False$` | `1` | `1` |

No health problem: `registry/health.json` absent (`tc-6403-health-absent.txt`).

### TC-6.4-04 — a running Story holds the restart back (BLOCKED)

Run twice, same result. First half, all 8 verify lines match (`tc-6404-facts.txt`):

```
stop_present False
asks 1
ask epic-6 6-2
notices delivery-manager 0
outcomes delivery-manager 1
notices review-lead 0
outcomes review-lead 0
```

The merge answered `ok`; the claim answered the refusal:

```
{"status": "refused", "code": "CF413", "message": "`epic-restart`: the Delivery Manager restarts after epic-6;
 claim a Story of epic-6 or wait for the restart to land"}
```

Held ask (`tc-6404b-ask-20261107T002440Z-24.json`, captured between the two halves):

```
[{"work_unit": "epic-6", "requested_at": "2026-11-07T00:24:38Z", "attempts": 1, "story_id": "6-2"}]
```

The runner log holds `epic-6: Story 6-2 has not ended; the Epic restart waits` once.

Second half. The park answered `ok`:

```
{"status": "ok", "code": "CF000", "message": "Done",
 "data": {"record_id": "01a1b364-d18c-7220-87bd-ded2466e601b", "from": "building", "to": "parked"}}
```

Run state after it (`tc-6404b-state-...jsonl`):

```
{"id": "0199a6f0-...644", ..., "from": "claimed", "to": "building", "lab_id": "lab-1"}
{"id":"01a1b364-d18c-7220-87bd-ded2466e601b","time":"2026-11-07T00:24:51.340Z","agent":"delivery-manager",
 "kind":"run.state-changed","request_id":"delivery-manager:run:6-2:park:6404","story_id":"6-2",
 "from":"building","to":"parked","lab_loop":0,"review_cycle":0,"reason":"the last Story of the unit ends"}
```

The restart landed, both steps, `fresh: true` (`tc-6404b-stop-...json`):

```
{"stopping": true, "mode": "restart", "started_at": "2026-11-07T00:25:44Z",
 "sessions": [{"agent_id": "delivery-manager", "end_reason": "epic-restart",
               "relaunch": {"role": "delivery-manager", "session_id": "1b6fc6f5-...", "fresh": true}},
              {"agent_id": "review-lead", "end_reason": "epic-restart",
               "relaunch": {"role": "review-lead", "session_id": "11cfb155-...", "fresh": true}}]}
```

`tc-6404b-retry.txt` reads `ask_units -`, `steps 2`, `notices delivery-manager 1`,
`key runner:notice:epic-restart:epic-6:6-2:delivery-manager`, `notices review-lead 1`, `key ...:review-lead`.
The ask is dropped: `tc-6404b-ask-after.json` is absent.

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| 155 | `grep -c 'socket_exit=0' ...restart.txt` | `1` | `1` |
| 156 | `grep -c '"to": "building"' .../runs/6-2/state.jsonl` | `1` | `1` |
| 190 | merge `status` | `ok` | `ok` |
| 191 | `^stop_present False$` | `1` | `1` |
| 192 | `notices dm 0`, `notices lead 0`, `outcomes dm 1`, `outcomes lead 0` | `1` each | `1`, `1`, `1`, `1` |
| 193 | `^asks 1$`, `^ask epic-6 6-2$` | `1`, `1` | `1`, `1` |
| 194 | claim `code`, `epic-restart` in message, `epic-6` in message | `CF413 True True` | `CF413 True True` |
| 195 | waits line count | `1` or more | `1` |
| 230 | park `status` | `ok` | `ok` |
| 231 | `grep -c '"to": "parked"' .../runs/6-2/state.jsonl` | `1` | `0` (FAIL) |
| 232 | `^steps 2$` | `1` | `1` |
| 233 | `notices dm 1`, both notice keys | `1`, `1`, `1` | `1`, `1`, `1` |
| 234 | `^ask_units -$` | `1` | `1` |

No health problem: `registry/health.json` absent in both runs.

## Defects

1. `TC-6.4-04` line 231: the case greps `'"to": "parked"'` in `runs/6-2/state.jsonl`. Every record the runner
   writes is compact JSON, because `jsonl_record_repository.py:182` is
   `json.dumps(record.to_dict(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)`. The record is
   there as `"to":"parked"`; the spaced pattern matches only the line the case seeded itself at line 88. Line
   156 passes for that same reason. BLOCKED, no patch made.
   Spacing-agnostic count on both runs: `grep -c '"to":"parked"'` prints `1`.

No product defect was found. The 6.4 behaviour these cases assert — a fresh relaunch with a new session id and
no resume, both `session.ended` reasons, the hold, the `CF413` refusal, the park, and the restart that lands
after it — was observed on the VM.

## Evidence

| Path | Holds |
| --- | --- |
| `case03.sh`, `case04.sh`, `case04b.sh` | each case's fenced blocks and verify commands in file order |
| `case03.log`, `case04.log`, `case04b.log` | the runs, `set -x` around every verify, `verify_exit` per line |
| `run-case.sh`, `run-case-b.sh` | the detached runner used to survive the `sleep 3600` stand-ins |
| `watch-ask.sh`, `watch-ask2.sh` | out-of-band observers for the ask, the stop record and the run state (not case lines) |
| `tc-6403/evidence/` | `tc-6403-claude-argv.jsonl`, `tc-6403-old-registry.json`, `tc-6403-new-registry.json`, `tc-6403-dm-sessions.jsonl`, `tc-6403-lead-sessions.jsonl`, `tc-6403-facts.txt`, both save answers, both inboxes, `tc-6403-health-absent.txt`, `tc-6403-restart.txt`, `tc-6403-runner.log` |
| `tc-6404/evidence/` | `tc-6404-facts.txt`, `tc-6404-merge.json`, `tc-6404-claim.json`, `tc-6404-park.json`, `tc-6404-retry.txt`, `tc-6404-run-state.jsonl`, `tc-6404-stop.json`, both inboxes, `tc-6404-health-absent.txt`, `tc-6404-runner.log` |
| `tc-6404b/evidence/` | the second run, plus the ask snapshots (`tc-6404b-ask-*.json`), the stop snapshot and the state snapshots |

## Guest state

Restored: the guest run folder `tests/uat/run/2026-11-07-06` removed, `/tmp/case0*.log` removed, `/tmp/cfuat-37`
absent, no `runner_app.py --home /tmp/cfuat-37`, no `tmux -L celestia` server, no `scratch-6403|6404` folder. The
guest's own scratch-product runner (`--home ~/.celestia/bmad-labs-celestia-factory-test`) was running before this
run and was left alone. No host file changed except this run folder.

`tart-box stop` run; `tart-box status` reads `tart-box: factory-lab is off`, `tart list` `stopped`.
