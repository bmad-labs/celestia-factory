# TC-1.10-01: A Protected write outside the Role's row is denied and reported

Proves Story 1.10 acceptance criterion 1 on a real hook process: a `PreToolUse` `Write` of
`.github/workflows/ci.yml` by a Review Lead is answered with `permissionDecision: deny` and `CF202`,
exit code 0, and the runner records one `guard.alert` with rule `protected-path`.

**Host / environment**: scratch Factory home under `$RUN_DIR/home`, served by the runner; the hook runs
as a child of the registered session's shell pane, so the runner binds the caller by process tree.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The Factory state worktree is ready, so the alert can be recorded (verify: `test -d "$FACTORY_HOME/gate/state/.factory"; echo $?` prints `0`)
- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"; echo $?` prints `0`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.10-01: `CF202` denies the write and one `guard.alert` reaches the runner

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/hooks.md` `PreToolUse` row; `shared/domain/rules/protected_path.py` `may_write`, `PROTECTED`, `WRITABLE`; `shared/domain/constants/alerts.py` `RULE_PROTECTED_PATH`; `ARCHITECTURE-SPINE.md` AD-9, AD-23

**Given** a registered session `review-lead` bound to this shell pane, with marker `n-uat` — the block below seeds it:  
```bash
mkdir -p "$FACTORY_HOME/registry" "$FACTORY_HOME/gate/state/.factory" "$RUN_DIR/work/review-lead/.github/workflows"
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
**And** the entry names the Review Lead, its marker and this pane's pid — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"] if x["agent_id"]=="review-lead"][0]; print(s["role"], s["marker"], s["pid"])'` prints `review-lead n-uat $PANE_PID`  
**And** the target file does not exist yet — verify: `test -e "$RUN_DIR/work/review-lead/.github/workflows/ci.yml"; echo $?` prints `1`  

**When** the Agent calls `Write` on the workflow file  
```bash
python3 - "$RUN_DIR/evidence/tc-1001-input.json" <<'PY'
import json, os, sys
json.dump({
    "session_id": os.environ["SESSION_ID"],
    "cwd": os.environ["RUN_DIR"] + "/work/review-lead",
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": os.environ["RUN_DIR"] + "/work/review-lead/.github/workflows/ci.yml"},
}, open(sys.argv[1], "w"))
PY
cat > "$RUN_DIR/tc-1001.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=review-lead FACTORY_AGENT_ID=review-lead "$FACTORY_HOME/bin/celestia-hook" pre-tool-use < "$RUN_DIR/evidence/tc-1001-input.json" > "$RUN_DIR/evidence/tc-1001.json" 2> "$RUN_DIR/evidence/tc-1001.err"
echo "exit=\$?" > "$RUN_DIR/evidence/tc-1001.exit"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-1001.sh" Enter
sleep 3
```

**Then** the hook exits 0, so Claude Code reads its JSON — verify: `cat "$RUN_DIR/evidence/tc-1001.exit"` prints `exit=0`  
**And** the answer denies the call with `CF202` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["hookSpecificOutput"]; print(d["hookEventName"], d["permissionDecision"], d["permissionDecisionReason"].startswith("CF202"))' "$RUN_DIR/evidence/tc-1001.json"` prints `PreToolUse deny True`  
**And** the reason names the rule in plain words — verify: `grep -c 'This path is Protected for your Role and PR kind' "$RUN_DIR/evidence/tc-1001.json"` prints `1`  
**And** the tool never ran, so the file is still absent — verify: `test -e "$RUN_DIR/work/review-lead/.github/workflows/ci.yml"; echo $?` prints `1`  
**And** the runner recorded one `guard.alert` for this deny — verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])]; a=[x for x in r if x["kind"]=="guard.alert"]; print(len(a), a[-1]["rule"], a[-1]["agent_id"], a[-1]["tool"], a[-1]["target"].endswith("/.github/workflows/ci.yml"))' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `1 protected-path review-lead Write True`  
**And** nothing went to stderr — verify: `test -s "$RUN_DIR/evidence/tc-1001.err"; echo $?` prints `1`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-1001.sh" "$RUN_DIR/evidence/tc-1001-input.json" "$RUN_DIR/evidence/tc-1001.json" \
      "$RUN_DIR/evidence/tc-1001.err" "$RUN_DIR/evidence/tc-1001.exit"
rm -rf "$RUN_DIR/work/review-lead"
```
