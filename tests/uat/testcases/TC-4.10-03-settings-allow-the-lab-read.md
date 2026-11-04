# TC-4.10-03: A shared Agent's settings allow the Lab read, and its launch adds no `--add-dir`

Proves Story 4.10 acceptance criterion 3, first half (`epics.md:1438-1439`, AD-15 `:428`, AD-8 `:288`):
the `--settings` file the runner renders for a shared Agent holds `Read(//<home>/work/lab-*/**)` in
`permissions.allow`, and the argv its `claude` runs with holds no `--add-dir`, so the Lab worktrees stay
read-only for that Agent.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`), 6/6 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, and the harness `claude` stand-in, which records each launch's argv in
`$FACTORY_HOME/registry/claude-argv.jsonl` before it sleeps. The PO session is registered with a pid that
is already gone, so one tick ends it as a closed window and launches it again through the one launch path;
that launch renders the settings and builds the argv. No real GitHub, keychain, product repo or User tmux
server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.10-03: the allow rule holds the double slash, the argv holds no `--add-dir`

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/README.md` "`--settings` per Role";
`shared/domain/rules/render_settings.py` (the double slash a `Read` rule needs);
`runtime/settings/po.json:13-21`; `shared/api/impl/claude_cli_process_api.py` `launch_argv`;
AD-15 `:428` (shared Agents read `work/lab-*/`); AD-8 `:288`; `epics.md` Story 4.10

**Given** a fresh harness home where the PO is registered but no settings file exists yet  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4103-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4103-harness.txt"
. "$HARNESS/env.sh"
# `start-harness.sh fresh` kills the private tmux server, and the tick keeps every session status while
# `tmux list-windows` fails, so the dead-pid PO would never be relaunched. One `factory` session is enough.
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
rm -f "$FACTORY_HOME/registry/claude-argv.jsonl"
test ! -e "$FACTORY_HOME/settings/po.json"
echo "settings-absent-exit=$?" > "$RUN_DIR/evidence/tc-4103-absent.txt"
DEAD_PID=$(python3 -c 'import os; print(os.getpid())')
echo "$DEAD_PID" > "$RUN_DIR/evidence/tc-4103-dead-pid.txt"
SESSION_PID="$DEAD_PID" python3 "$HARNESS/write-session.py" po po "Nahida" \
  > "$RUN_DIR/evidence/tc-4103-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4103-session.txt" "$RUN_DIR/evidence/tc-4103-absent.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4103-harness.txt"` prints `3`)  
**And** the private tmux server answers with a `factory` session (verify: `tmux -L celestia has-session -t factory; echo $?` prints `0`)  
**And** no rendered settings file exists yet (verify: `cat "$RUN_DIR/evidence/tc-4103-absent.txt"` prints `settings-absent-exit=0`)  
**And** the registered pid is gone, so the tick ends and resumes that session (verify: `ps -p "$(cat "$RUN_DIR/evidence/tc-4103-dead-pid.txt")" > /dev/null 2>&1; echo $?` prints `1`)  

**When** one tick launches the PO again and the case reads the rendered settings and the live argv  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
for _ in $(seq 1 40); do test -s "$FACTORY_HOME/registry/claude-argv.jsonl" && break; sleep 5; done
cp "$FACTORY_HOME/registry/claude-argv.jsonl" "$RUN_DIR/evidence/tc-4103-argv.jsonl"
cp "$FACTORY_HOME/settings/po.json" "$RUN_DIR/evidence/tc-4103-po-settings.json"
PANE_PID="$(tmux -L celestia list-panes -t factory:'Nahida' -F '#{pane_pid}')"
echo "$PANE_PID" > "$RUN_DIR/evidence/tc-4103-pane.txt"
ps -o command= -p "$PANE_PID" > "$RUN_DIR/evidence/tc-4103-live-argv.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4103-argv.jsonl" "$RUN_DIR/evidence/tc-4103-live-argv.txt"
```
**Then** at least one launch ran, and the last launch's argv names the rendered settings file (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; argv=rows[-1]["argv"]; print(len(rows) >= 1, argv[argv.index("--settings")+1] == sys.argv[2])' "$RUN_DIR/evidence/tc-4103-argv.jsonl" "$FACTORY_HOME/settings/po.json"` prints `True True`)  
**And** the allow list holds the Lab read rule with its double slash (verify: `python3 -c 'import json,os,sys; home=os.environ["FACTORY_HOME"]; allow=json.load(open(sys.argv[1]))["permissions"]["allow"]; print([r for r in allow if "/work/lab-*/**" in r] == ["Read(/" + home + "/work/lab-*/**)"])' "$RUN_DIR/evidence/tc-4103-po-settings.json"` prints `True`)  
**And** the rule starts `Read(//` and ends at the Lab glob (verify: `python3 -c 'import json,sys; allow=json.load(open(sys.argv[1]))["permissions"]["allow"]; r=[x for x in allow if "/work/lab-*/**" in x][0]; print(r.startswith("Read(//"), r.endswith("/work/lab-*/**)"))' "$RUN_DIR/evidence/tc-4103-po-settings.json"` prints `True True`)  
**And** the live argv holds no `--add-dir` (verify: `grep -c -- '--add-dir' "$RUN_DIR/evidence/tc-4103-live-argv.txt"` prints `0`, and `grep -c -- '--add-dir' "$RUN_DIR/evidence/tc-4103-argv.jsonl"` prints `0`)  
**And** the live argv holds the rendered settings path (verify: `grep -c -- "--settings $FACTORY_HOME/settings/po.json" "$RUN_DIR/evidence/tc-4103-live-argv.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
