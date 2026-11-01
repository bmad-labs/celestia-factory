# TC-1.13-03: A sleep gap is recorded and the recovery pass resumes a dead session

Proves Story 1.13 acceptance criterion 3 on a real runner: after the Mac sleeps with the Factory
running, the next tick sees the wall clock ahead of the monotonic clock, writes one `runner.sleep`
record with the interval, and the refresh entry of the same tick records and resumes every session
that died. Every Factory clock then skips that interval through `AwakeDuration`.

**Status**: BLOCKED (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). The
guest refuses sleep. `sudo pmset sleepnow` answers `Unable to sleep system: error 0xe00002e2` from an SSH
shell and from the guest's own console shell, with the runner's `caffeinate` stopped first.
`tart suspend factory-lab` followed by `tart run` did not restore memory: the guest came back after a cold
boot (`uptime` 13 s), so the runner process did not survive and wrote no `runner.sleep` record. A Mac that
can suspend with the runner alive is needed.

**Host / environment**: a Mac with a real Factory start: the product repo, the GitHub App and keychain, at
least the PO session live, and the runner under launchd.

## Preconditions

- [ ] The Factory is running and its Agents are live (verify: `celestia status` prints the Agents, and `tmux -L celestia list-windows -t factory` lists one window per Agent)
- [ ] No sleep is logged for this period yet (verify: `tail -1 "$HOME/.celestia/<repo>/gate/state/.factory/runner/sleeps.jsonl" 2>/dev/null || echo "no sleep logged"`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.13-03: The gap is logged, the dead session comes back, and the clocks skip the interval

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-12 "Sleep"; `02-factory-records/runner.sleep.md` and `P_SLEEP.schema.json`; `01-project-structure/shared-domain.md` (`AwakeDuration`, `ClockApi.awake_since`); `modules/sessions/usecases/recover_after_sleep_usecase.py`; `modules/sessions/usecases/refresh_session_status_usecase.py`; `shared/domain/types/awake_duration.py`

**Given** the Factory runs with its sessions live — verify: `python3 -c 'import json,os; s=json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"]; print(len(s))'` prints the number of registered sessions  
**And** the sleep log holds no record yet — verify: `test ! -s "$HOME/.celestia/<repo>/gate/state/.factory/runner/sleeps.jsonl" && echo "empty"` prints `empty`  

**When** the Mac sleeps for at least two minutes and wakes  
```bash
date -u +%Y-%m-%dT%H:%M:%SZ > "$RUN_DIR/evidence/tc-1303-before.txt"
sudo pmset sleepnow
```

**Then** the runner wrote one `runner.sleep` record for the interval — verify: `python3 -c 'import json,os; p=os.path.expanduser("~/.celestia/<repo>/gate/state/.factory/runner/sleeps.jsonl"); r=[json.loads(l) for l in open(p)]; x=r[-1]; print(x["kind"], x["agent"], x["from"], x["to"], x["seconds"] >= 61)'` prints `runner.sleep runner <from> <to> True`  
**And** its interval covers the sleep — verify: the `from` is at or before the recorded wake-side start and the `to` is after it, both ISO-8601 UTC  
**And** the record matches `P_SLEEP` — verify: `uv run --no-project python -c 'import json,os,jsonschema; b=os.path.expanduser("~/.celestia/<repo>/gate/state/.factory/"); s=json.load(open("$PROJECT_ROOT/runtime/celestia/shared/files/repositories/schemas/02-factory-records/runner.sleep.schema.json")); jsonschema.validate([json.loads(l) for l in open(b+"runner/sleeps.jsonl")][-1], s); print("valid")'` prints `valid`  

**Given** one Agent's tab was closed before the sleep, so its session died  
**When** the tick that logged the sleep runs  
**Then** the session is recorded and resumed — verify: `python3 -c 'import json,os; p=os.path.expanduser("~/.celestia/<repo>/gate/state/.factory/agents/<agent-id>/sessions.jsonl"); r=[json.loads(l) for l in open(p)]; print([(x["kind"], x.get("end_reason")) for x in r][-2:])'` prints a `session.ended` with `window-closed` or `crash` followed by `session.started` with `resumed: true`  
**And** the new window runs `claude` with the same session id — verify: `tmux -L celestia list-panes -t factory:'<display name>' -F '#{pane_pid}'` prints the registry pid, and `ps -o command= -p <pid>` holds `--resume <session id>`  

**When** a clock measures the age of a Help Request that was open across the sleep  
**Then** the sleep interval is skipped — verify: `AwakeDuration` answers the awake seconds only, which the unit test `runtime/celestia/shared/domain/types/test_awake_duration.py` and `runtime/celestia/shared/api/impl/test_system_clock_api.py` pin; on the real home, `tail -1` of the sleep log is what `ClockApi.awake_since` reads  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1303-before.txt"
```
