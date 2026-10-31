# TC-1.17-04: A Profile change does not touch a running session; its launch Profile decides

Proves Story 1.17 acceptance criteria 3 and 4: a session that reaches a limit of the Profile it launched
with gets a `signal-restart` step, even when the Profile on disk now says something else, and a session
that launched with a higher limit gets no step.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-06`).

**Host / environment**: the same scratch home as TC-1.17-01. Two registry entries with a live pid each: `po`
launched with `max_compactions = 2` and `architect` with `max_compactions = 9`. `/tmp/cfuat-17/runtime/config/profiles/po.toml`
(the Runner's own config) was then changed to `max_compactions = 9`. A stand-in `claude` reports both
sessions live and `idle`, so no window or process is needed.

## Preconditions

- [ ] Both entries read `idle` and their stored `profile.max_compactions` are 2 and 9
  (verify: `python3 -c 'import json,sys; print([(s["agent_id"], s["status"], s["profile"]["max_compactions"]) for s in json.load(open(sys.argv[1]))["sessions"]])' "$FACTORY_HOME/registry/sessions.json"`)
- [ ] The file on disk says 9 (verify: `grep max_compactions /tmp/cfuat-17/runtime/config/profiles/po.toml`)
- [ ] No restart record exists (verify: `test ! -f "$FACTORY_HOME/registry/stop.json"`)

---

### TC-1.17-04: The session that launched with 2 restarts; the one that launched with 9 does not

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 "A session's Profile never changes while it runs; a Profile change takes effect at the next restart"; `01-project-structure/modules.md` `RestartOnSignalUseCase`

**Given** `po` launched with `max_compactions = 2`, `architect` with 9, and the Profile file now says 9  
**When** both sessions reach 2 compactions and the 5 s `tick` runs  
**Then** `registry/stop.json` holds one step, for `po`, with `mode: restart` and `end_reason: signal-restart`  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["mode"], [(s["agent_id"], s["end_reason"]) for s in d["sessions"]])' "$FACTORY_HOME/registry/stop.json"`
  prints `restart [('po', 'signal-restart')]`  
**And** the step names the session id and Role the relaunch needs  
  — verify: the same file prints `{'role': 'po', 'session_id': '6f1c2d3e-…'}`  
**And** `po` got one `notice` item that names the deployed runtime, so it saves before the signal  
  — verify: `head -1 "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"`  
**And** `architect` got no step, so the file on disk did not decide  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-17
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-06/summary.md`.
