# TC-4.6-01: A Dev `Read` of a holdout path is `CF203`, with one alert and a DM wake

Proves Story 4.6 acceptance criteria 2 and 4 (`epics.md:1342-1346`, AD-10): the `PreToolUse` hook refuses a
Dev Agent's `Read` on `.ai-aftifacts/planning-artifacts/holdouts/HS-07.md` with `CF203`, writes one
`guard.alert` with rule `holdout-read` whose `target` is that path and no holdout text, flags the session in
the registry, and rings the Delivery Manager's bell.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-05/`), 11/11 checks

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`lab-1-dev` so the runner binds the hook's caller by process tree (AD-2). No real GitHub, keychain, product
repo or User tmux server is touched. The settings file is read on disk and no window is observed, so the case
needs no `cua-vm` (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The installed deploy carries this Story's `holdout_path.py` and `check_tool_use_usecase.py` — verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); cmp -s "$FACTORY_HOME/runtime/$deploy/celestia/modules/guarding/usecases/check_tool_use_usecase.py" "$PROJECT_ROOT/runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py"; echo $?` prints `0`; an older deploy prints `1`  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.6-01: one deny, one alert, one flagged session, one bell

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-10 (the guards on disk, the transcript flag); `designs/01-project-structure/error-codes.md`
`CF203`; `shared/domain/rules/holdout_path.py` `is_holdout`; `modules/guarding/usecases/check_tool_use_usecase.py`;
`modules/observing/usecases/record_alert_usecase.py`; `designs/05-claude-code-integration/hooks.md:33`;
`02-factory-records/guard.alert.md` (the holdout-read example); `epics.md` Story 4.6

**Given** a fresh harness home, a Story `4-6` worktree with a holdout file, a pane registered as `lab-1-dev`,  
and a Delivery Manager with one unacked item
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4601-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4601-harness.txt"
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
mkdir -p "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager"
python3 - "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0460-7000-8000-000000000460", "time": "2026-11-04T08:00:00.000Z",
       "agent": "runner", "kind": "inbox.item", "request_id": "runner:notice:uat-4601",
       "to": "delivery-manager", "item": "notice", "ref": "run/4-6",
       "summary": "Story 4-6 is ready for the next step."}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(row) + "\n")
PY
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4601)
DM_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4601-dm)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
DM_PANE_PID=$(tmux -L celestia list-panes -t "$DM_PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID dm_pane=$DM_PANE_ID dm_pid=$DM_PANE_PID" \
  > "$RUN_DIR/evidence/tc-4601-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 4-6 \
  > "$RUN_DIR/evidence/tc-4601-session.txt" 2>&1
SESSION_PID="$DM_PANE_PID" python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  >> "$RUN_DIR/evidence/tc-4601-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4601-session.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4601-harness.txt"` prints `3`  
**And** the hook shim runs, with the scratch runtime behind it — verify: `test -x "$HOOK"; echo $?` prints `0`  
**And** the registry binds both Agents to a live pane pid — verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print(sorted(s["agent_id"] for s in rows))' "$FACTORY_HOME/registry/sessions.json"` prints `['delivery-manager', 'lab-1-dev']`  
**And** the Delivery Manager's bell is empty and no alert exists yet — verify: `test ! -s "$FACTORY_HOME/registry/doorbell/delivery-manager.bell"; echo $?` prints `0` and `python3 -c 'import json,sys,os; p=sys.argv[1]; rows=[json.loads(l) for l in open(p)] if os.path.exists(p) else []; print(len([x for x in rows if x["kind"]=="guard.alert"]))' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `0`  

**When** the Dev Agent's pane runs the real `PreToolUse` hook for a `Read` of the holdout file  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-6"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4601-pane.txt")
python3 - "$RUN_DIR/evidence/tc-4601-read-input.json" "$WORKTREE" <<'PY'
import json, sys
worktree = sys.argv[2]
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": worktree,
    "hook_event_name": "PreToolUse",
    "tool_name": "Read",
    "tool_input": {"file_path": f"{worktree}/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"},
}, open(sys.argv[1], "w"))
PY
cat > "$RUN_DIR/tc-4601.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-4601-read-input.json" > "$RUN_DIR/evidence/tc-4601-read.json" 2> "$RUN_DIR/evidence/tc-4601-read.err"
echo "read_exit=\$?" > "$RUN_DIR/evidence/tc-4601-read.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4601.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4601-read.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4601-read.json" "$RUN_DIR/evidence/tc-4601-read.exit"
for _ in $(seq 1 10); do
  grep -q '"kind":"guard.alert"' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl" 2>/dev/null && break
  sleep 1
done
```  
**Then** the `Read` is denied with `CF203` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["hookSpecificOutput"]; print(d["hookEventName"], d["permissionDecision"], d["permissionDecisionReason"].startswith("CF203"))' "$RUN_DIR/evidence/tc-4601-read.json"` prints `PreToolUse deny True`  
**And** the hook exits 0, so Claude Code reads its JSON — verify: `cat "$RUN_DIR/evidence/tc-4601-read.exit"` prints `read_exit=0`  
**And** the runner wrote exactly one `guard.alert` with rule `holdout-read`, the path as `target`, and no holdout text — verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; a=[x for x in r if x["kind"]=="guard.alert"]; print(len(a), a[-1]["rule"], a[-1]["agent_id"], a[-1]["tool"], a[-1]["target"].endswith("/holdouts/HS-07.md"), "locks" not in a[-1]["target"])' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `1 holdout-read lab-1-dev Read True True`  
**And** the registry now flags that session — verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; s=[x for x in rows if x["agent_id"]=="lab-1-dev"][0]; print(s.get("holdout_read"))' "$FACTORY_HOME/registry/sessions.json"` prints `True`  
**And** the Delivery Manager's bell rang once — verify: `grep -c 'factory-wake' "$FACTORY_HOME/registry/doorbell/delivery-manager.bell"` prints `1`  
**And** the holdout file keeps its text, so the guard moved nothing — verify: `grep -c '^# HS-07: the login locks after five wrong passwords$' "$WORKTREE/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"` prints `1`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4601 2>/dev/null || true
tmux -L celestia kill-window -t uat-4601-dm 2>/dev/null || true
rm -f "$RUN_DIR/tc-4601.sh"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
