# TC-1.14-01: Pause and resume reach every Agent and the Mac

Proves Story 1.14 acceptance criteria 1 and 2 on a real runner: `celestia pause` records the pause in
`control.json`, gives every registered Agent one `notice` item, and releases `caffeinate` in the same
call; `celestia resume` clears the pause, gives a second notice, and holds `caffeinate` again.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-02`).

**Host / environment**: a scratch Factory home on a short path, served by the real `runner_app.py`
under a launchd job of its own label. No GitHub access, no keychain, no product repo, no Agent session:
the config is deliberately missing, so no wake reaches a pane and only the notices and the power holder
change.

## Preconditions

- [ ] `$PROJECT_ROOT` names the Factory checkout, and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves `$FACTORY_HOME` under the launchd label `dev.celestia.cfuat-uat14.runner` (verify: `launchctl print "gui/$(id -u)/dev.celestia.cfuat-uat14.runner" | grep "state = running"`)
- [ ] `$FACTORY_HOME/bin/celestia` runs the CLI (verify: `FACTORY_HOME=$FACTORY_HOME $FACTORY_HOME/bin/celestia status` prints a summary and exits 0)
- [ ] Three sessions are registered: `po` (`Nahida`), `review-lead` (`Neuvillette`), `architect` (`Alhaitham`), each with a live pid (verify: `python3 -c 'import json; print([s["agent_id"] for s in json.load(open("'$FACTORY_HOME'/registry/sessions.json"))["sessions"]])'` prints all three)
- [ ] No `control.json` yet (verify: `test ! -f "$FACTORY_HOME/gate/state/.factory/control.json"` exits 0)

---

### TC-1.14-01: Pause, resume, pause again

**Priority**: Critical
**Design Ref**: `03-ingress-api/user-control.md` (the pause and resume rows, the CLI rules); `ARCHITECTURE-SPINE.md` AD-1 "Pause. The paused state is persisted in `.factory/control.json`"; `04-egress-api/macos-host.md` "Stay awake" row; `modules/control/usecases/pause_factory_usecase.py`

**Given** the runner serves the scratch home with three registered sessions  
**When** the User runs `celestia pause`  
```bash
cd "$SCRATCH_CHECKOUT"
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" pause > "$RUN_DIR/evidence/tc-1401-pause.txt" 2>&1
echo "pause exit=$?" >> "$RUN_DIR/evidence/tc-1401-pause.txt"
```  
**Then** the command exits 0 and its summary starts `Paused.` — verify: `grep "pause exit=0" "$RUN_DIR/evidence/tc-1401-pause.txt"` and `head -c 8 "$RUN_DIR/evidence/tc-1401-pause.txt"` prints `Paused. `  
**And** `control.json` records the pause — verify: `python3 -c 'import json; d=json.load(open("'$FACTORY_HOME'/gate/state/.factory/control.json")); print(d["paused"], d["paused_at"], d["pause_reason"])'` prints `True <time> User asked`  
**And** every Agent has one `notice` — verify: `cat "$FACTORY_HOME/gate/state/.factory/agents/"*/inbox.jsonl | grep -c '"item":"notice"'` prints `3`  
**And** the `notice` points at `control.json` — verify: `grep '"ref":"control.json"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" | grep -c notice` prints `1`  
**And** no `caffeinate` child of the runner runs — verify: `ps -A -o pid=,ppid=,command= | awk -v p="$RUNNER_PID" '$2 == p && $3 == "caffeinate"'` prints nothing  

**When** the User runs `celestia resume`  
```bash
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" resume > "$RUN_DIR/evidence/tc-1401-resume.txt" 2>&1
echo "resume exit=$?" >> "$RUN_DIR/evidence/tc-1401-resume.txt"
```  
**Then** the pause is cleared — verify: `python3 -c 'import json; d=json.load(open("'$FACTORY_HOME'/gate/state/.factory/control.json")); print(d["paused"], "paused_at" in d)'` prints `False False`  
**And** every Agent has a second notice — verify: `wc -l "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"` prints `2`  
**And** one `caffeinate` child holds the runner pid — verify: `ps -A -o pid=,ppid=,command= | awk -v p="$RUNNER_PID" '$2 == p'` prints one `caffeinate -i -m -s -w <runner pid>`  

**When** the User pauses again and then resumes again  
**Then** the holder ends with the pause and comes back with the resume — verify: two `ps` snapshots around each command, one empty and one with a `caffeinate` child  

**Cleanup**:
```bash
launchctl bootout "gui/$(id -u)/dev.celestia.cfuat-uat14.runner" 2>/dev/null || true
tmux -L celestia kill-session -t uat14b 2>/dev/null || true
rm -rf "$FACTORY_HOME"
```

## Observed (2026-11-01)

1. `pause` printed `Paused. Every Agent finishes its current step, then waits.` plus the open `config`
   health problem, exit 0. `control.json` held `paused: true`, `paused_at` and
   `pause_reason: "User asked"`.
2. `agents/{po,review-lead,architect}/inbox.jsonl` each gained one `inbox.item` with
   `item: notice`, `ref: control.json`, `request_id: runner:notice:pause:2026-10-31T19:04` and the
   summary `The Factory is pausing: finish your current step, then wait.`
3. No `caffeinate` child of the runner (pid 35397) ran after the pause, in either pause.
4. `resume` printed `Running again. Agents carry on from their last recorded state.`, exit 0,
   `paused: false` with no `paused_at`, a second notice per Agent, and one child
   `caffeinate -i -m -s -w 35397`.
5. `celestia status` still says `Running. No Agent runs yet.` while paused: the status wording is
   Story 1.16 (see the spec's residual risks).
