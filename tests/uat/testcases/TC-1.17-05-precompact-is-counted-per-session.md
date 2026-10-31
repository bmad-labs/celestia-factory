# TC-1.17-05: The `PreCompact` report is counted per session

Proves the Story 1.17 clause "`PreCompact` reports are counted per session for this check", with the real
deployed `celestia-hook`, the real runner socket and the real caller binding.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-06`).

**Host / environment**: the same scratch home as TC-1.17-01. The `po` session's pid is a shell that reads one
command from a FIFO, so the hook runs as its child and the runner binds the call to that session (AD-2). The
hook script is `$FACTORY_HOME/bin/celestia-hook`, the shim the deploy wrote, so it runs the deployed
`hook_app.py`.

## Preconditions

- [ ] `$FACTORY_HOME/bin/celestia-hook` names the deployed runtime (verify: `cat "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] The `po` entry reads `compactions: 0, compactions_unplanned: 0`
- [ ] `/tmp/cfuat-17/hook-in.json` holds `{"session_id": "6f1c2d3e-…", "hook_event_name": "PreCompact", "trigger": "auto"}`

---

### TC-1.17-05: One `auto` report counts one compaction and one unplanned compaction

**Priority**: High
**Design Ref**: `05-claude-code-integration/hooks.md` "`PreCompact` … `auto` counts as unplanned (D23)"; `06-data-modeling/registry-sessions.jsonc` `compactions`

**Given** a registered `idle` session with no compaction  
**When** a `PreCompact` report arrives with `trigger: auto`, run as a child of that session's pid  
```bash
FACTORY_HOME="$FACTORY_HOME" FACTORY_AGENT_ID=po FACTORY_ROLE=po \
  "$FACTORY_HOME/bin/celestia-hook" pre-compact < /tmp/cfuat-17/hook-in.json
```  
**Then** the hook exits 0 and prints nothing, so Claude Code goes on  
  — verify: `echo $?` prints `0` and the output file holds only the exit line  
**And** the session's counts read `compactions 1, compactions_unplanned 1`  
  — verify: `python3 -c 'import json,sys; print([(s["agent_id"], s["compactions"], s["compactions_unplanned"]) for s in json.load(open(sys.argv[1]))["sessions"]])' "$FACTORY_HOME/registry/sessions.json"`
  prints `[('po', 1, 1), …]`  
**And** a second report brings it to 2, which is the limit TC-1.17-04 acts on  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-17
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-06/summary.md`.
