# TC-1.17-06: A due session ends through the shutdown order and comes back on the deployed runtime

Proves Story 1.17 acceptance criterion 3 end to end: a session at its limit is ended through the Story 1.14
order (notice, final save or its timeout, SIGTERM, SIGKILL, `session.ended` with `signal-restart`) and
launched again with the new arguments.

**Status**: BLOCKED (2026-11-01, `tests/uat/run/2026-11-01-06`). The shutdown half is observed; the relaunch
half cannot run here. A Factory is running on this Mac on the private tmux server `-L celestia`: its
`factory` session holds the display name `Nahida` of the same Term Set, so `LaunchSessionHandler` refuses
the relaunch (`CF603`) and the harness must not touch that session. The User runs this case with no Factory
running.

**Host / environment**: the same scratch home as TC-1.17-01. The `po` session's pid is a shell that never
calls `celestia final-save`, so the 180 s timeout is the path taken.

## Preconditions

- [ ] No Factory session runs on `tmux -L celestia` (verify: `tmux -L celestia has-session -t factory` exits non-zero)
- [ ] The `po` entry reads `idle` with its Profile limit reached (verify: `python3 -c 'import json,sys; print([(s["agent_id"], s["compactions"], s["profile"]["max_compactions"]) for s in json.load(open(sys.argv[1]))["sessions"]])' "$FACTORY_HOME/registry/sessions.json"`)

---

### TC-1.17-06: The step ends the session with `signal-restart` and launches it again

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 "Shutdown (R11)" and the restart exception; `01-project-structure/modules.md` `RestartOnSignalUseCase`; `02-factory-records/session.ended.md`

**Given** a registered `idle` session past its `max_compactions` and no Factory on the private tmux server  
**When** the tick records its step and 180 s pass with no `celestia final-save`  
```bash
grep "signal-restart" "$FACTORY_HOME/gate/state/.factory/agents/po/sessions.jsonl"
```  
**Then** `session.ended` carries `end_reason: signal-restart` and `final_save: false`  
  — verify: `python3 -c 'import json,sys; print([(r["kind"], r.get("end_reason"), r.get("final_save")) for r in map(json.loads, open(sys.argv[1]))])'`  
**And** the registry entry is gone, and the window is closed  
**And** a `LaunchSessionCommand` starts the session again with `--resume` of its session id, a fresh
`--settings` from the deployed runtime, and no `--model` change  
  — verify: the new registry entry's `runtime_sha` is the deployed SHA and `window_id` is a new window  
**And** the step is dropped and `registry/stop.json` is gone, so `celestia status` never reads `stopped`  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-17
```

## Observed (2026-11-01)

The shutdown half passed: `session.ended` with `end_reason: signal-restart`, `final_save: false`, the entry
removed and the pid killed. The relaunch was refused three times with `Another live session is named
Nahida`, which opened health problem `restart` and dropped the step. See
`tests/uat/run/2026-11-01-06/summary.md`.
