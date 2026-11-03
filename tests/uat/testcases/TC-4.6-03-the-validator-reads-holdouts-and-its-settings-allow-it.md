# TC-4.6-03: The App Validator's own holdout calls are allowed, and its settings carry no deny rule

Proves Story 4.6 acceptance criteria 1 and 3 (`epics.md:1339-1341,1344`, AD-10): each of the six non-Validator
settings templates carries both double-slash `Read` deny rules while `validator.json` carries none, and the
`PreToolUse` hook allows the App Validator's `Read` and `Bash` calls on a holdout path with no alert.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-05/`), 10/10 checks

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`lab-1-validator`. No real GitHub, keychain, product repo or User tmux server is touched. The settings file is
read on disk and no window is observed, so the case needs no `cua-vm` (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The installed deploy carries this Story's `check_tool_use_usecase.py` — verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); cmp -s "$FACTORY_HOME/runtime/$deploy/celestia/modules/guarding/usecases/check_tool_use_usecase.py" "$PROJECT_ROOT/runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py"; echo $?` prints `0`; an older deploy prints `1`  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.6-03: the one Role that may read them

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-10 (the App Validator reads holdouts from its own worktree); `designs/01-project-structure/configuration.md:150`
(the deny rule for every Role but the App Validator); `shared/domain/rules/render_settings.py` `holdout_deny_rules`,
`broken_pins`; `modules/sessions/commands/handlers/launch_session_handler.py` `_holdout_deny`;
`modules/guarding/usecases/check_tool_use_usecase.py`; `epics.md` Story 4.6

**Given** a fresh harness home, a Validator worktree with a holdout file, and a pane registered as  
`lab-1-validator`
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4603-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4603-harness.txt"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
if [ ! -x "$HOOK" ]; then
  printf '#!/bin/sh\nexec uv run --no-project "%s/runtime/celestia/apps/hook_app.py" "$@"\n' \
    "$(dirname "$FACTORY_HOME")" > "$HOOK"
  chmod +x "$HOOK"
fi
WORKTREE="$FACTORY_HOME/work/lab-1/validator"
mkdir -p "$WORKTREE/.ai-aftifacts/planning-artifacts/holdouts"
printf '# HS-07: the login locks after five wrong passwords\n' \
  > "$WORKTREE/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4603)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4603-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Albedo" \
  > "$RUN_DIR/evidence/tc-4603-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4603-session.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4603-harness.txt"` prints `3`  
**And** the registry binds `lab-1-validator` to the pane's pid — verify: `python3 -c 'import json,re,sys; rows=json.load(open(sys.argv[1]))["sessions"]; pid=int(re.search(r"pid=(\d+)", open(sys.argv[2]).read()).group(1)); s=[x for x in rows if x["agent_id"]=="lab-1-validator"][0]; print(s["role"], s["pid"] == pid)' "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4603-pane.txt"` prints `validator True`  
**And** no alert exists yet — verify: `python3 -c 'import json,sys,os; p=sys.argv[1]; rows=[json.loads(l) for l in open(p)] if os.path.exists(p) else []; print(len([x for x in rows if x["kind"]=="guard.alert"]))' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `0`  

**When** the Validator's pane runs the real `PreToolUse` hook for a `Read` of the holdout file and for a `Bash`  
command that reads it  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
HOOK="$FACTORY_HOME/bin/celestia-hook"
WORKTREE="$FACTORY_HOME/work/lab-1/validator"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4603-pane.txt")
python3 - "$RUN_DIR" "$WORKTREE" <<'PY'
import json, sys
run_dir, worktree = sys.argv[1], sys.argv[2]
holdout = f"{worktree}/.ai-aftifacts/planning-artifacts/holdouts/HS-07.md"
base = {"session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "cwd": worktree,
        "hook_event_name": "PreToolUse"}
json.dump({**base, "tool_name": "Read", "tool_input": {"file_path": holdout}},
          open(f"{run_dir}/evidence/tc-4603-read-input.json", "w"))
json.dump({**base, "tool_name": "Bash", "tool_input": {"command": f"cat {holdout}"}},
          open(f"{run_dir}/evidence/tc-4603-cat-input.json", "w"))
PY
cat > "$RUN_DIR/tc-4603.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-4603-read-input.json" > "$RUN_DIR/evidence/tc-4603-read.json" 2> "$RUN_DIR/evidence/tc-4603-read.err"
echo "read_exit=\$?" > "$RUN_DIR/evidence/tc-4603-read.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-4603-cat-input.json" > "$RUN_DIR/evidence/tc-4603-cat.json" 2> "$RUN_DIR/evidence/tc-4603-cat.err"
echo "cat_exit=\$?" > "$RUN_DIR/evidence/tc-4603-cat.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4603.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4603-cat.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4603-read.exit" "$RUN_DIR/evidence/tc-4603-cat.exit"
sleep 2
```  
**Then** both calls exit 0 and answer nothing, so neither is denied — verify: `cat "$RUN_DIR/evidence/tc-4603-read.exit" "$RUN_DIR/evidence/tc-4603-cat.exit"` prints `read_exit=0` then `cat_exit=0`, and `test -s "$RUN_DIR/evidence/tc-4603-read.json"; echo $?` prints `1`, and `test -s "$RUN_DIR/evidence/tc-4603-cat.json"; echo $?` prints `1`  
**And** the Validator's calls wrote no alert — verify: `python3 -c 'import json,sys,os; p=sys.argv[1]; rows=[json.loads(l) for l in open(p)] if os.path.exists(p) else []; print(len([x for x in rows if x["kind"]=="guard.alert"]))' "$FACTORY_HOME/gate/state/.factory/alerts.jsonl"` prints `0`  
**And** the registry keeps the Validator unflagged, so its transcript resumes — verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; s=[x for x in rows if x["agent_id"]=="lab-1-validator"][0]; print(s.get("holdout_read", False))' "$FACTORY_HOME/registry/sessions.json"` prints `False`  

**When** the six non-Validator templates and the Validator template are read from disk  
```bash
export RUN_DIR
python3 - "$PROJECT_ROOT/runtime/settings" <<'PY' | tee "$RUN_DIR/evidence/tc-4603-settings.txt"
import json, pathlib, sys
folder = pathlib.Path(sys.argv[1])
first = "Read(/{{home}}/work/*/.ai-aftifacts/planning-artifacts/holdouts/**)"
second = "Read(/{{home}}/work/*/*/.ai-aftifacts/planning-artifacts/holdouts/**)"
blocked = ["po", "architect", "delivery-manager", "review-lead", "operations-director", "dev"]
for role in blocked:
    deny = json.loads((folder / f"{role}.json").read_text())["permissions"].get("deny", [])
    print(role, deny == [first, second])
validator = json.loads((folder / "validator.json").read_text())["permissions"]
print("validator", "deny" not in validator)
PY
cat "$RUN_DIR/evidence/tc-4603-settings.txt"
```  
**Then** each of the six carries both rules in the template's `{{home}}` form; the rendered `Read(//…)` form is unit-proved by `test_launch_session_handler.py::test_should_render_both_holdout_deny_rules_when_a_non_validator_session_launches` — verify: `grep -c ' True$' "$RUN_DIR/evidence/tc-4603-settings.txt"` prints `7`  
**And** the Validator template carries no deny key — verify: `grep -c '^validator True$' "$RUN_DIR/evidence/tc-4603-settings.txt"` prints `1`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4603 2>/dev/null || true
rm -f "$RUN_DIR/tc-4603.sh"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
