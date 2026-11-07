# UAT run 2026-11-07-05 — Story 6.4, Epic restart for the Delivery Manager and the Review Lead

Branch `feat/6-4-epic-restart`, uncommitted. VM `factory-lab` (macOS 15.7.7), headless boot
(`tart-box start`); no window observation was needed, so `cua-vm` was not enabled. Guest paths are
`/Users/admin/celestia-factory/...`; every `$RUN_DIR` below is a folder of this run. The host tree was
synced with the `AGENTS.md` §15 `rsync` command before the first case.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-6.4-01 | PASS | 11/11 verify lines match. `tc-6401-stop.json` holds `mode restart` with 2 steps, each `end_reason epic-restart` and `relaunch.fresh true`; each Role's inbox holds one notice keyed `runner:notice:epic-restart:epic-6:6-3:<role>`; the DM's bell holds 2 wakes (`w-1`, `w-2`), the Review Lead's 1. Run twice, same result (`tc-6401`, `tc-6401b`). |
| TC-6.4-02 | PASS | 8/8 verify lines match. Both `session.ended` records read `epic-restart` with `final_save False`; `standins_kept 0`; `stop_present False`; the runner log holds 2 lines `no final save within 180 s before epic-restart; the session is stopped and its save is logged as missed`. |
| TC-6.4-03 | BLOCKED | 8 of 10 verify lines match; the product behaviour the case exists to prove is observed. Two lines cannot pass as written: line 165 reads `data.acknowledged` from a plain-text CLI answer, and line 167 expects the display name `Ashblade`, which the product never carries over. Case repair needed; no patch made. |
| TC-6.4-04 | BLOCKED | 8 of 11 verify lines match. The held ask, the silent merge and the `CF413` refusal are observed. The second half cannot run as written: the case appends the Story's `merged` record with `cat >>`, and the loop's state publisher discards any state-file change the runner did not write, so the guard keeps blocking. Case repair needed; no patch made. |

## Case detail

Every folder is under `tests/uat/run/2026-11-07-05/`. Each case ran from its own `caseNN.sh`: the case's
fenced blocks and verify commands in file order, verbatim, plus the guest `PATH` and the
`RUN_DIR`/`PROJECT_ROOT` prefix the test plan exports. Each script ran detached through `run-case.sh`,
because the case's own `sleep 3600 &` stand-ins inherit stdout and would hold an attached `ssh` channel
for an hour; the blocks themselves are unchanged.

### TC-6.4-01 — one restart record, two notices, handover first (PASS)

```
mode restart
steps 2
step delivery-manager notice epic-restart True delivery-manager
step review-lead notice epic-restart True review-lead
notices delivery-manager 1
outcomes delivery-manager 1
key runner:notice:epic-restart:epic-6:6-3:delivery-manager
order True
unit True
request True
wakes delivery-manager 2
notices review-lead 1
outcomes review-lead 0
key runner:notice:epic-restart:epic-6:6-3:review-lead
order True
unit True
request True
wakes review-lead 1
```

The merge answered `{"status": "ok", "code": "CF000", "data": {"outcome": "PR 51 squash-merged to
staging with the epic-6 retrospective reviewed by the Review Lead"}}`. The notice summary is the
contract the case checks:

```
`celestia handover write --scope epic --work-unit epic-6 --request-id <id> --text <note>`. Write your
Diary, Agent Memory and a Wiki Proposal, then run `celestia final-save`.
```

`tc-6401b-health.json` is absent: the Epic restart raised no health problem. The DM bell's two wakes and
the Review Lead's one are in `tc-6401-dm-bell.txt` and `tc-6401-lead-bell.txt`.

### TC-6.4-02 — the 180 s timeout ends both sessions (PASS)

```
ended delivery-manager 1 epic-restart False
ended review-lead 1 epic-restart False
standins_kept 0
stop_present False
```

```
2026-11-06 23:55:41,660 WARNING ...advance_stop_usecase: delivery-manager: no final save within 180 s before epic-restart; the session is stopped and its save is logged as missed
2026-11-06 23:55:41,661 WARNING ...advance_stop_usecase: review-lead: no final save within 180 s before epic-restart; the session is stopped and its save is logged as missed
```

### TC-6.4-03 — both sessions come back fresh (BLOCKED)

Observed facts (`tc-6403-facts.txt`):

```
launch Domain Keeper --session-id
prompt Load the factory-delivery-manager skill and follow its boot read order.
launch Neuvillette --session-id
prompt Load the factory-review-lead skill and follow its boot read order.
old_sessions 0
stop_present False
ended delivery-manager 1 epic-restart True
ended review-lead 1 epic-restart True
```

The relaunched sessions carry the AC: a new id, `resumed: false`, the Role skill prompt.

```
dm   session.ended   1b6fc6f5  epic-restart  final_save=True
dm   session.started e8fd2e3e  resumed=False display_name=Domain Keeper
lead session.ended   11cfb155  epic-restart  final_save=True
lead session.started d751d539  resumed=False display_name=Neuvillette
```

| Case line | Command | Expected | Observed |
| --- | --- | --- | --- |
| 165 | `python3 -c '... json.load(open(dm-save.json))["data"]["acknowledged"]'` | `True` | `JSONDecodeError`: the file holds `Done` |
| 167 | `grep -c '^launch Ashblade --session-id$'` | `1` | `0`; the launch names `Neuvillette` |

Both failures are in the case, not the product:

- `celestia final-save` is one of the two commands the CLI keeps out of the response-object path
  (`cli_app.py:280` `as_object` is false for it; `cli_app.py:298` prints `plain_summary`). The response
  data does hold the field (`final_save_presenter.py:10` returns `{"acknowledged": True}`); the case
  needs `celestia final-save --json`.
- A fixed Role's display name comes from the Term Set, not from the registry entry a case invented:
  `launch_session_handler.py:109` is `command.display_name or config.term_set.display_name(...)`,
  and `runtime/config/term-sets/teyvat.toml:13` is `review-lead = "Neuvillette"`. `Relaunch` holds no
  display name (`shutdown.py:36-45`). The case registered `Ashblade`, which the product never assigns
  to `review-lead`.

Line 168 met its stated value: `grep -c -- '--resume'` printed `0` (its exit status is 1 because no line
matched, so the script's `verify_exit` reads 1).

### TC-6.4-04 — a running Story holds the restart back (BLOCKED)

First half, all 8 verify lines match:

```
stop_present False
asks 1
ask epic-6 6-2
notices delivery-manager 0
outcomes delivery-manager 1
notices review-lead 0
outcomes review-lead 0
```

The claim answer is the refusal the case asks for:

```
{"status": "refused", "code": "CF413", "message": "`epic-restart`: the Delivery Manager restarts
after epic-6; claim a Story of epic-6 or wait for the restart to land"}
```

`grep -c 'epic-6: Story 6-2 has not ended; the Epic restart waits'` printed 3.

Second half failed. `tc-6404-retry.txt`:

```
ask_units epic-6
steps 0
notices delivery-manager 0
key -
notices review-lead 0
key -
```

`registry/epic-restart.json` after the 150 s wait:

```
[{"work_unit": "epic-6", "requested_at": "2026-11-07T00:00:57Z", "attempts": 3, "story_id": "6-2"}]
```

The cause is in the runner log at the tick that followed the case's append:

```
2026-11-07 00:02:03,933 WARNING ...commit_state_usecase: rejected a change the runner did not write:
  .factory/runs/6-2/state.jsonl (kept as
  .factory/archive/rejected/20261107T000203932984Z/.factory/runs/6-2/state.jsonl)
2026-11-07 00:02:04,016 INFO  ...epic_restart_usecase: epic-6: Story 6-2 has not ended; the Epic restart waits
```

`CommitStateUseCase` keeps only the paths the write journal names
(`commit_state_usecase.py:45-49`, `runner_wrote(change.path, written)`), and restores the rest
(`:69-71`). The case's `cat >> "$FACTORY/runs/6-2/state.jsonl"` carries no journal note, so the record
is discarded and `unit_still_running` keeps answering Story 6-2
(`epic_restart.py:67-75`: a Story with no run state counts as not ended). The earlier seed of the same
file survived only because the publisher had not run yet.

Repair for the case, not applied: note the path the way TC-6.3-02 seeds its run records
(`echo runs/6-2/state.jsonl >> "$FACTORY_HOME/registry/write-journal.txt"`), or end the Story from a
registered Dev session with `celestia run set`.

## Defects

1. `TC-6.4-03` line 165: the case calls `celestia final-save` and parses the answer as JSON. The CLI
   prints plain text for that command unless `--json` is passed. BLOCKED.
2. `TC-6.4-03` line 167: the case registers the Review Lead as `Ashblade` and expects the relaunch to
   keep that name. The Term Set owns a fixed Role's name (`Neuvillette`), and `Relaunch` carries no
   display name. BLOCKED.
3. `TC-6.4-04` line 197: the case appends a run-state record with `cat >>` and no write-journal note,
   so AD-5's state publisher rejects and restores it; the restart never lands. BLOCKED.
4. Note, not a failure: `TC-6.4-03` line 168 prints `0` as the case says but exits 1, because `grep -c`
   returns 1 when it counts nothing. Any runner that reads the exit status instead of the printed value
   will mark the line failed.

No product defect was found in the paths these four cases exercise: the 6.4 behaviour they assert
(one restart record, fresh relaunch, both `session.ended` reasons, the hold and the `CF413` refusal)
was observed on the VM.

## Evidence

| Path | Holds |
| --- | --- |
| `case01.sh`, `case01b.sh`, `case02.sh`…`case04.sh` | each case's fenced blocks and verify commands in file order |
| `caseNN.log` | its run, `set -x` around every verify, `verify_exit` per line |
| `run-case.sh` | the detached runner used to survive the case's `sleep 3600` stand-ins |
| `tc-6401/evidence/` | `tc-6401-stop.json`, `tc-6401-dm-inbox.jsonl`, `tc-6401-lead-inbox.jsonl`, `tc-6401-dm-bell.txt`, `tc-6401-lead-bell.txt`, `tc-6401-facts.txt`, `tc-6401-merge.json`, `tc-6401-registry.json`, harness and restart output, `runner.log` |
| `tc-6401b/evidence/` | the same, plus `tc-6401b-health.json` (absent: no problem raised) and both `sessions.jsonl` |
| `tc-6402/evidence/` | `tc-6402-facts.txt`, `tc-6402-registry.json`, `tc-6402-runner.log`, both `sessions.jsonl`, both inboxes, restart output |
| `tc-6403/evidence/` | `tc-6403-facts.txt`, `tc-6403-old-registry.json`, `tc-6403-new-registry.json`, `tc-6403-claude-argv.jsonl`, both `sessions.jsonl`, both save answers, restart output |
| `tc-6404/evidence/` | `tc-6404-facts.txt`, `tc-6404-retry.txt`, `tc-6404-ask.json`, `tc-6404-claim.json`, `tc-6404-merge.json`, both inboxes, `tc-6404-runner.log`, `tc-6404-runner-final.log` |

## Guest state

Restored: the guest run folder removed, `/tmp/cfuat-37` absent, no `runner_app.py --home /tmp/cfuat-37`,
no `tmux -L celestia` server, no `scratch-6401|6401b|6402|6403|6404` folder. The guest's own
scratch-product runner (`--home ~/.celestia/bmad-labs-celestia-factory-test`) was running before this run
and was left alone. No host file changed except this run folder.

`tart-box stop` run; `tart-box status` reads `tart-box: factory-lab is off`, `tart list` `stopped`.
