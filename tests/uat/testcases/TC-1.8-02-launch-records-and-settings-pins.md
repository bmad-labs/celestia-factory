# TC-1.8-02: A launch registers the session and records what it started with

Proves Story 1.8 acceptance criterion 3 and the settings half of criterion 2: each launch writes the
rendered `--settings` file for its Agent with the pinned keys and its own marker, binds the registry
entry to the window and its `claude` pid, and appends one `session.started` naming model, effort,
autocompact window, runtime SHA and transcript path.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). Every pin,
the marker, the `session.started` record and the skills symlink matched. The model is the Profile's
model, so the check reads it from the registry entry.

**Host / environment**: a started Factory on a product repo and the Factory's own tmux server; a real
`celestia start`.

## Preconditions

- [ ] The Factory is running on the product repo (verify: `celestia status` reports the runner answering)
- [ ] The five shared Agents are registered after the start (verify: `python3 -c 'import json,os; print(len(json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"]))'` prints `5`)
- [ ] The rendered settings files exist for the five Agent ids (verify: `ls ~/.celestia/<repo>/settings` lists `po.json`, `architect.json`, `delivery-manager.json`, `review-lead.json`, `operations-director.json`)
- [ ] The five work folders are pre-trusted in the Factory config (verify: `python3 -c 'import json,os; d=json.load(open(os.path.expanduser("~/.celestia/<repo>/claude/.claude.json"))); print(sorted(v["hasTrustDialogAccepted"] for k,v in d["projects"].items() if "/work/" in k))'` prints `[True, True, True, True, True]`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.8-02: The registry, the rendered settings and the `session.started` record agree

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/README.md` "`--settings` per Role"; `shared/domain/rules/render_settings.py` `broken_pins`; `02-factory-records/session.started.md`; `06-data-modeling/registry-sessions.jsonc`; `ARCHITECTURE-SPINE.md` AD-1, AD-2

**Given** the PO session started and its window is alive — verify: `tmux -L celestia list-windows -t factory -F '#{window_name} #{pane_pid}' | grep '^Nahida '`  
**And** its registry entry names the pane pid and a UUID session id — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"] if x["agent_id"]=="po"][0]; print(s["pid"], len(s["session_id"]), s["status"])'` prints `<PO pane pid> 36 starting`  

**When** the User reads the rendered settings file of the PO Agent  
```bash
HOME_DIR="$HOME/.celestia/<repo>"
stat -f '%Lp' "$HOME_DIR/settings/po.json" > "$RUN_DIR/evidence/tc-0802-mode.txt"
python3 -c 'import json,os; h=os.path.expanduser("~/.celestia/<repo>"); d=json.load(open(h+"/settings/po.json")); print(d["disableAllHooks"], d["crossSessionInbound"], d["cleanupPeriodDays"], d["permissions"]["defaultMode"], d["env"]["FACTORY_SETTINGS_MARKER"].startswith("n-"), d["hooks"]["PreToolUse"][0]["hooks"][0]["command"].endswith("/bin/celestia-hook pre-tool-use"), d["hooks"]["SessionStart"][0]["hooks"][0]["timeout"], len(d["env"]["FACTORY_SETTINGS_MARKER"]))' > "$RUN_DIR/evidence/tc-0802-settings.txt"
```

**Then** the file is readable by its owner only — verify: `cat "$RUN_DIR/evidence/tc-0802-mode.txt"` prints `600`  
**And** it keeps every pin and names this launch's marker — verify: `cat "$RUN_DIR/evidence/tc-0802-settings.txt"` prints `False accept 30 acceptEdits True True 10 18`  
**And** the marker in the file is the one the running session carries — verify: `python3 -c 'import json,os,re; h=os.path.expanduser("~/.celestia/<repo>"); m=json.load(open(h+"/settings/po.json"))["env"]["FACTORY_SETTINGS_MARKER"]; s=[x for x in json.load(open(h+"/registry/sessions.json"))["sessions"] if x["agent_id"]=="po"][0]; print(m == s["marker"])'` prints `True`  
**And** the Agent's history holds one `session.started` with the Profile it started with — verify: `python3 -c 'import json,os; h=os.path.expanduser("~/.celestia/<repo>"); e=[x for x in json.load(open(h+"/registry/sessions.json"))["sessions"] if x["agent_id"]=="po"][0]; r=[json.loads(l) for l in open(h+"/gate/state/.factory/agents/po/sessions.jsonl") if json.loads(l)["kind"]=="session.started"][-1]; print(r["resumed"], r["model"]==e["profile"]["model"], r["effort"]==e["profile"]["effort"], r["autocompact_window"]==e["profile"]["autocompact_window"], len(r["runtime_sha"]), r["transcript"].endswith(r["session_id"]+".jsonl"))'` prints `False True True True 40 True`  
**And** `~/.claude/skills/` is linked as the Factory config's `skills/` — verify: `test -L ~/.celestia/<repo>/claude/skills; echo $?` prints `0`, and `readlink ~/.celestia/<repo>/claude/skills` prints `$HOME/.claude/skills`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-0802-mode.txt" "$RUN_DIR/evidence/tc-0802-settings.txt"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

PASS. `settings/po.json` was mode `600`; its pins read `False accept 30 acceptEdits True True 10 18`; the
file's `FACTORY_SETTINGS_MARKER` equalled the registry entry's `marker`; `session.started` read
`False copilot-opus-5.5 high 1000000 40 True`; `claude/skills` was a symlink to
`$HOME/.claude/skills`. The registry entry read `<PO pane pid> 36 busy` — `busy` rather than
`starting`, because the five Agents were already working when the case read it.
