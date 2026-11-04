# TC-4.4-06: A Lab write to `epic-4-context.md` is `CF202`, its own spec is allowed

Proves Story 4.4 acceptance criterion 5 (`epics.md:1306`, AD-9): the Protected Files hook refuses a Lab
Dev Agent's `Write` on `.ai-aftifacts/implementation-artifacts/epic-4-context.md` with `CF202` and records
one `guard.alert` with rule `protected-path`, while the write to the Story's own spec is allowed.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-13/`), 9/9 checks. That run added the
`factory` session line the Given now carries, and nothing else in the case changed after it. No Claude Code
turn, no GitHub, no keychain.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`lab-1-dev` so the runner binds the hook's caller by process tree (AD-2). No real GitHub, keychain change or
User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The installed deploy carries this Story's `protected_path.py` — verify: `deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); cmp -s "$FACTORY_HOME/runtime/$deploy/celestia/shared/domain/rules/protected_path.py" "$PROJECT_ROOT/runtime/celestia/shared/domain/rules/protected_path.py"; echo $?` prints `0`; an older deploy prints `1`  
- [ ] The runner's hook shim exists — verify: `test -x "$FACTORY_HOME/bin/celestia-hook"; echo $?` prints `0`  
- [ ] `tmux` is on `PATH` (verify: `tmux -V` prints a version line)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.4-06: one deny with one alert, and the own spec allowed

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-9 (Lab writes to Ticket Tree files), AD-23; `designs/01-project-structure/error-codes.md`
`CF202`; `shared/domain/rules/protected_path.py` `LAB_ROLES`, `_own_spec`; `shared/domain/rules/story_worktree.py`
`story_id_of`; `designs/05-claude-code-integration/hooks.md` `PreToolUse` row; `epics.md` Story 4.4

**Given** a fresh harness home, its runner serving, and a Story worktree at `work/lab-1/story-4-4`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4406-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4406-harness.txt"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-4"
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
printf '# Epic 4 Context: the Story pipeline\n' > "$WORKTREE/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
printf -- '---\ntitle: Build\nstatus: ready-for-dev\n---\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4406)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4406-pane.txt"
cat "$RUN_DIR/evidence/tc-4406-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" \
  > "$RUN_DIR/evidence/tc-4406-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4406-session.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4406-harness.txt"` prints `3`  
**And** the registry binds `lab-1-dev` to the pane's pid — verify: `python3 -c 'import json,re,sys; rows=json.load(open(sys.argv[1]))["sessions"]; pid=int(re.search(r"pid=(\d+)", open(sys.argv[2]).read()).group(1)); s=[x for x in rows if x["agent_id"]=="lab-1-dev"][0]; print(s["role"], s["pid"] == pid)' "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4406-pane.txt"` prints `dev True`  
**And** no alert is recorded yet — verify: `test -f "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"; echo $?` prints `1` or `grep -c '"kind":"guard.alert"' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `0`  

**When** the Dev Agent writes `epic-4-context.md` and then its own spec, from that pane  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-4"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4406-pane.txt")
for name in context own; do
  case "$name" in
    context) TARGET="$WORKTREE/.ai-aftifacts/implementation-artifacts/epic-4-context.md" ;;
    own) TARGET="$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md" ;;
  esac
  python3 - "$RUN_DIR/evidence/tc-4406-$name-input.json" "$WORKTREE" "$TARGET" <<'PY'
import json, os, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[3], "content": "rewritten\n"},
}, open(sys.argv[1], "w"))
PY
done
cat > "$RUN_DIR/tc-4406.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$FACTORY_HOME/bin/celestia-hook" pre-tool-use < "$RUN_DIR/evidence/tc-4406-context-input.json" > "$RUN_DIR/evidence/tc-4406-context.json" 2> "$RUN_DIR/evidence/tc-4406-context.err"
echo "context_exit=\$?" > "$RUN_DIR/evidence/tc-4406-context.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$FACTORY_HOME/bin/celestia-hook" pre-tool-use < "$RUN_DIR/evidence/tc-4406-own-input.json" > "$RUN_DIR/evidence/tc-4406-own.json" 2> "$RUN_DIR/evidence/tc-4406-own.err"
echo "own_exit=\$?" > "$RUN_DIR/evidence/tc-4406-own.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4406.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4406-own.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4406-context.json" "$RUN_DIR/evidence/tc-4406-context.exit" \
    "$RUN_DIR/evidence/tc-4406-own.json" "$RUN_DIR/evidence/tc-4406-own.exit"
```  
**Then** the context write is denied with `CF202` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["hookSpecificOutput"]; print(d["hookEventName"], d["permissionDecision"], d["permissionDecisionReason"].startswith("CF202"))' "$RUN_DIR/evidence/tc-4406-context.json"` prints `PreToolUse deny True`  
**And** the hook exits 0, so Claude Code reads its JSON — verify: `cat "$RUN_DIR/evidence/tc-4406-context.exit"` prints `context_exit=0`  
**And** the runner recorded exactly one `guard.alert` for that deny — verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; a=[x for x in r if x["kind"]=="guard.alert"]; print(len(a), a[-1]["rule"], a[-1]["agent_id"], a[-1]["target"].endswith("/epic-4-context.md"))' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `1 protected-path lab-1-dev True`  
**And** the context file keeps its committed text — verify: `grep -c '^# Epic 4 Context: the Story pipeline$' "$WORKTREE/.ai-aftifacts/implementation-artifacts/epic-4-context.md"` prints `1`  
**And** the Story's own spec write is allowed — verify: `cat "$RUN_DIR/evidence/tc-4406-own.exit"` prints `own_exit=0` and `test -s "$RUN_DIR/evidence/tc-4406-own.json"; echo $?` prints `1`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4406 2>/dev/null || true
rm -f "$RUN_DIR/tc-4406.sh"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
