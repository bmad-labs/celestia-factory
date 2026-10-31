# TC-1.10-02: `gh` writes are denied and `gh` reads pass

Proves Story 1.10 acceptance criterion 2 on a real hook process: a `Bash` call of `gh pr merge 42
--squash` is answered with `permissionDecision: deny` and `CF204`, one `guard.alert` with rule `gh-write`
reaches the runner, and a `gh pr view 42` read is allowed with no answer at all.

**Host / environment**: scratch Factory home under `$RUN_DIR/home`, served by the runner; the hook runs
as a child of the registered session's shell pane, so the runner binds the caller by process tree.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The Factory state worktree is ready, so the alert can be recorded (verify: `test -d "$FACTORY_HOME/gate/state/.factory"; echo $?` prints `0`)
- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"; echo $?` prints `0`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.10-02: The `gh` write is refused, the `gh` read is not

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/hooks.md` `PreToolUse` row and "the runner owns writes"; `shared/domain/rules/gh_write_command.py` `is_gh_write`; `shared/domain/constants/alerts.py` `RULE_GH_WRITE`; `ARCHITECTURE-SPINE.md` AD-9, D12

**Given** a registered session bound to this shell pane, with marker `n-uat` — the block below seeds it:  
```bash
mkdir -p "$FACTORY_HOME/registry" "$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY_HOME/registry/sessions.json" "$SESSION_ID" "$PANE_PID" <<'PY'
import json, sys
path, session_id, pid = sys.argv[1], sys.argv[2], int(sys.argv[3])
document = {"sessions": [{
    "agent_id": "review-lead", "role": "review-lead", "session_id": session_id, "pid": pid,
    "display_name": "Neuvillette", "window_id": "@1", "marker": "n-uat",
    "runtime_sha": "0" * 40, "started_at": "2026-10-31T00:00:00Z", "status": "idle",
    "compactions": 0, "compactions_unplanned": 0,
}], "updated_at": "2026-10-31T00:00:00Z"}
open(path, "w").write(json.dumps(document, indent=2) + "\n")
PY
```
**And** the entry's pid is this shell pane's, so the runner binds the hook to it — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"] if x["agent_id"]=="review-lead"][0]; print(s["pid"])'` prints `$PANE_PID`  
**And** no `gh-write` alert was recorded yet — verify: `grep -c '"rule":"gh-write"' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl" 2>/dev/null || true` prints `0`  

**When** the Agent calls `Bash` with a `gh` write, then with a `gh` read  
```bash
python3 - "$RUN_DIR/evidence" <<'PY'
import json, os, sys
cwd = os.environ["RUN_DIR"] + "/work/review-lead"
for name, command in (("tc-1002-merge", "gh pr merge 42 --squash"), ("tc-1002-view", "gh pr view 42")):
    json.dump({"session_id": os.environ["SESSION_ID"], "cwd": cwd,
               "hook_event_name": "PreToolUse", "tool_name": "Bash",
               "tool_input": {"command": command}}, open(f"{sys.argv[1]}/{name}-input.json", "w"))
PY
cat > "$RUN_DIR/tc-1002.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=review-lead FACTORY_AGENT_ID=review-lead "$FACTORY_HOME/bin/celestia-hook" pre-tool-use < "$RUN_DIR/evidence/tc-1002-merge-input.json" > "$RUN_DIR/evidence/tc-1002-merge.json" 2> "$RUN_DIR/evidence/tc-1002-merge.err"
echo "exit=\$?" > "$RUN_DIR/evidence/tc-1002-merge.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=review-lead FACTORY_AGENT_ID=review-lead "$FACTORY_HOME/bin/celestia-hook" pre-tool-use < "$RUN_DIR/evidence/tc-1002-view-input.json" > "$RUN_DIR/evidence/tc-1002-view.json" 2> "$RUN_DIR/evidence/tc-1002-view.err"
echo "exit=\$?" > "$RUN_DIR/evidence/tc-1002-view.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-1002.sh" Enter
sleep 4
```

**Then** the write is denied with `CF204` and exit 0 — verify: `cat "$RUN_DIR/evidence/tc-1002-merge.exit"` prints `exit=0`, and `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["hookSpecificOutput"]; print(d["permissionDecision"], d["permissionDecisionReason"].startswith("CF204"))' "$RUN_DIR/evidence/tc-1002-merge.json"` prints `deny True`  
**And** the reason tells the Agent to write through `celestia` — verify: `grep -c 'Write to GitHub through .celestia. commands, not .gh.' "$RUN_DIR/evidence/tc-1002-merge.json"` prints `1`  
**And** the runner recorded one `gh-write` alert for it — verify: `python3 -c 'import json,sys; a=[x for x in map(json.loads, open(sys.argv[1])) if x["kind"]=="guard.alert" and x["rule"]=="gh-write"]; print(len(a), a[-1]["tool"], a[-1]["target"])' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `1 Bash gh`  
**And** the read passes with exit 0 and no answer at all — verify: `cat "$RUN_DIR/evidence/tc-1002-view.exit"` prints `exit=0`, and `test -s "$RUN_DIR/evidence/tc-1002-view.json"; echo $?` prints `1`, and `test -s "$RUN_DIR/evidence/tc-1002-view.err"; echo $?` prints `1`  
**And** the read reported nothing, so the alert count is still one — verify: `grep -c '"rule":"gh-write"' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `1`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-1002.sh" "$RUN_DIR/evidence"/tc-1002-*.json "$RUN_DIR/evidence"/tc-1002-*.err \
      "$RUN_DIR/evidence"/tc-1002-*.exit
```
