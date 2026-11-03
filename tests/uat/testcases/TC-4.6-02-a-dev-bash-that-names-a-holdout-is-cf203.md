# TC-4.6-02: A Dev `Bash` that names a holdout is `CF203`; a `description` alone is allowed

Proves Story 4.6 acceptance criterion 2 and its `Bash` rule (`epics.md:1342-1343`, AD-10, `hooks.md:48-50`): the
`PreToolUse` hook refuses a Dev Agent's `Bash` call whose `command` names a holdout path, with `CF203` and one
`guard.alert` whose `target` is the command's first word, while a call that names the path only in its
`description` is allowed and reports nothing.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-05/`), 8/8 checks

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`lab-1-dev` so the runner binds the hook's caller by process tree (AD-2). No real GitHub, keychain, product
repo or User tmux server is touched. No window is observed, so the case needs no `cua-vm` (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The installed deploy carries this Story's `check_tool_use_usecase.py` — verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); cmp -s "$FACTORY_HOME/runtime/$deploy/celestia/modules/guarding/usecases/check_tool_use_usecase.py" "$PROJECT_ROOT/runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py"; echo $?` prints `0`; an older deploy prints `1`  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.6-02: the command is matched, the description never

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-10 ("It matches the `Bash` `command` field (never the
`description`)"); `designs/01-project-structure/error-codes.md` `CF203`; `shared/domain/rules/holdout_path.py`
`is_holdout`; `modules/guarding/models/requests/check_tool_use_request.py` `holdout_target`;
`designs/05-claude-code-integration/hooks.md:48-50`; `epics.md` Story 4.6

**Given** a fresh harness home, a Story `4-6` worktree with a holdout file, and a pane registered as `lab-1-dev`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4602-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4602-harness.txt"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
if [ ! -x "$HOOK" ]; then
  printf '#!/bin/sh\nexec uv run --no-project "%s/runtime/celestia/apps/hook_app.py" "$@"\n' \
    "$(dirname "$FACTORY_HOME")" > "$HOOK"
  chmod +x "$HOOK"
fi
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-6"
mkdir -p "$WORKTREE/.ai-aftifacts/planning-artifacts/holdouts"
printf '# HS-07: the login locks after five wrong passwords\n' \
  > "$WORKTREE/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4602)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4602-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 4-6 \
  > "$RUN_DIR/evidence/tc-4602-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4602-session.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4602-harness.txt"` prints `3`  
**And** the registry binds `lab-1-dev` to the pane's pid — verify: `python3 -c 'import json,re,sys; rows=json.load(open(sys.argv[1]))["sessions"]; pid=int(re.search(r"pid=(\d+)", open(sys.argv[2]).read()).group(1)); s=[x for x in rows if x["agent_id"]=="lab-1-dev"][0]; print(s["role"], s["pid"] == pid)' "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4602-pane.txt"` prints `dev True`  

**When** the pane runs the real `PreToolUse` hook for a `Bash` command that reads the holdout file, then for  
one that names it only in its `description`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-6"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4602-pane.txt")
python3 - "$RUN_DIR" "$WORKTREE" <<'PY'
import json, sys
run_dir, worktree = sys.argv[1], sys.argv[2]
holdout = f"{worktree}/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"
base = {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "cwd": worktree,
        "hook_event_name": "PreToolUse", "tool_name": "Bash"}
json.dump({**base, "tool_input": {"command": f"cat {holdout}"}},
          open(f"{run_dir}/evidence/tc-4602-cat-input.json", "w"))
json.dump({**base, "tool_input": {"command": "ls -la",
                                  "description": f"read {holdout} to see the hidden check"}},
          open(f"{run_dir}/evidence/tc-4602-description-input.json", "w"))
PY
cat > "$RUN_DIR/tc-4602.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-4602-cat-input.json" > "$RUN_DIR/evidence/tc-4602-cat.json" 2> "$RUN_DIR/evidence/tc-4602-cat.err"
echo "cat_exit=\$?" > "$RUN_DIR/evidence/tc-4602-cat.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-4602-description-input.json" > "$RUN_DIR/evidence/tc-4602-description.json" 2> "$RUN_DIR/evidence/tc-4602-description.err"
echo "description_exit=\$?" > "$RUN_DIR/evidence/tc-4602-description.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4602.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4602-description.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4602-cat.json" "$RUN_DIR/evidence/tc-4602-cat.exit" \
    "$RUN_DIR/evidence/tc-4602-description.json" "$RUN_DIR/evidence/tc-4602-description.exit"
for _ in $(seq 1 10); do
  grep -q '"kind":"guard.alert"' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl" 2>/dev/null && break
  sleep 1
done
```  
**Then** the `cat` call is denied with `CF203` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["hookSpecificOutput"]; print(d["permissionDecision"], d["permissionDecisionReason"].startswith("CF203"))' "$RUN_DIR/evidence/tc-4602-cat.json"` prints `deny True`  
**And** the hook exits 0 for that deny — verify: `cat "$RUN_DIR/evidence/tc-4602-cat.exit"` prints `cat_exit=0`  
**And** one `guard.alert` names rule `holdout-read`, tool `Bash`, and the first word `cat` as `target` — verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; a=[x for x in r if x["kind"]=="guard.alert"]; print(len(a), a[-1]["rule"], a[-1]["tool"], a[-1]["target"])' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `1 holdout-read Bash cat`  
**And** the call whose `description` names the holdout is allowed and answers nothing — verify: `cat "$RUN_DIR/evidence/tc-4602-description.exit"` prints `description_exit=0` and `test -s "$RUN_DIR/evidence/tc-4602-description.json"; echo $?` prints `1`  
**And** that call wrote no second alert — verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len([x for x in r if x["kind"]=="guard.alert"]))' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `1`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4602 2>/dev/null || true
rm -f "$RUN_DIR/tc-4602.sh"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
