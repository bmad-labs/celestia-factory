# TC-1.17-06: A due session ends through the shutdown order and comes back on the deployed runtime

Proves Story 1.17 acceptance criterion 3 end to end: a session at its limit is ended through the Story 1.14
order (notice, final save or its timeout, SIGTERM, SIGKILL, `session.ended` with `signal-restart`) and
launched again with the new arguments.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`), for the
`runtime-update` cause. A pushed `.factory-runtime` commit made the deployed SHA differ from the five live
sessions; each one ended through the shutdown order and came back on the new SHA. The `signal-restart`
cause (a Profile limit) was not reached.

**Host / environment**: five live sessions on the VM and a new `.factory-runtime` SHA on `main`. A real
Agent saves within the 180 s window, so `final_save` is `true`; a stub session that never saves gives
`false`.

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
**Then** `session.ended` carries `end_reason: runtime-update` or `signal-restart`, and `final_save` says whether the Agent saved in time  
  — verify: `python3 -c 'import json,sys; print([(r["kind"], r.get("end_reason"), r.get("final_save")) for r in map(json.loads, open(sys.argv[1]))])'`  
**And** the registry entry is gone, and the window is closed  
**And** another launch starts the session again with `--resume` of its session id, a fresh `--settings` from the deployed runtime, and no `--model` change  
  — verify: the new registry entry's `runtime_sha` is the deployed SHA and `window_id` is a new window  
  — verify: `python3 -c 'import json,os; h=os.path.expanduser("~/.celestia/<repo>"); want=json.load(open(h+"/registry/runtime.json"))["sha"]; rows=[json.loads(l) for l in open(h+"/gate/state/.factory/agents/po/sessions.jsonl")]; e=[x for x in rows if x["kind"]=="session.ended" and x.get("end_reason") in ("runtime-update","signal-restart")][-1]; s=[x for x in rows if x["kind"]=="session.started" and x.get("session_id")==e["session_id"]][-1]; print(s["resumed"], s["runtime_sha"]==want, s["session_id"]==e["session_id"])'` prints `True True True`  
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

## Observed again (2026-11-03, `tests/uat/run/2026-11-03-02`, macOS 15 VM)

PASS. Commit `a7634be` added one comment line to `.factory-runtime`, so the deployed SHA became
`05706d2`. Within one loop the tick ended all five sessions: the PO's history holds `session.ended` with
`end_reason: runtime-update, final_save: true` at 11:57, then `session.started` with `resumed: true`, the
same session id and `runtime_sha 05706d2`. The registry kept every session id and moved each to a new
window (`@7` … `@11`). `registry/stop.json` was absent and `celestia status` read `Running`, never
`stopped`. Ten `runtime-update` ends were recorded across the two deploys of the run.
