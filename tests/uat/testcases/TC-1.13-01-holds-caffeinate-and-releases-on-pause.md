# TC-1.13-01: The runner holds `caffeinate` for its own pid and releases it when paused

Proves Story 1.13 acceptance criterion 1 on a real runner: the loop holds
`caffeinate -i -m -s -w <runner pid>` while the Factory runs and is not paused, releases it when
`control.json` records `paused: true`, takes it again when the pause is cleared, and loses it when
the runner stops, because `-w` ends `caffeinate` with the runner.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-01`).

**Host / environment**: a scratch Factory home on a short path, served by the real `runner_app.py`.
No GitHub access, no keychain, no product repo, no Agent session: the config is deliberately missing,
so only the `control` loop entry runs.

## Preconditions

- [ ] `$PROJECT_ROOT` names the Factory checkout, and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No runner serves the scratch home yet (verify: `pgrep -fl "runner_app.py --home $FACTORY_HOME"` prints nothing)
- [ ] The home holds the folders the runner expects (verify: `mkdir -p "$FACTORY_HOME/registry" "$FACTORY_HOME/gate/state/.factory" "$FACTORY_HOME/logs"`)

---

### TC-1.13-01: Hold, release on pause, hold again, release on stop

**Priority**: Critical
**Design Ref**: `04-egress-api/macos-host.md` "Power and processes" (Stay awake row); `ARCHITECTURE-SPINE.md` AD-1 "The runner runs under a launchd `KeepAlive` job … holds `caffeinate -i -m -s -w <runner pid>`"; `modules/control/usecases/watch_power_usecase.py`; `shared/api/impl/macos_power_api.py`

**Given** the runner serves the scratch home — verify: `RUNNER_PID="$(ps -o pid=,command= -p "$(pgrep -f "runner_app.py --home $FACTORY_HOME" | paste -sd, -)" | awk '/MacOS\/Python/ {print $1}')"; echo "$RUNNER_PID" > "$RUN_DIR/evidence/tc-1301-runner-pid.txt"; ps -o pid=,command= -p "$RUNNER_PID"` prints the `Python` runner process (the `uv run` wrapper is its parent)  
**And** the Factory is not paused — verify: `test ! -f "$FACTORY_HOME/gate/state/.factory/control.json" && echo "no pause recorded"` prints `no pause recorded`  

**When** the loop has run once with no pause recorded  
```bash
sleep 65
pgrep -fl "caffeinate -i -m -s -w" > "$RUN_DIR/evidence/tc-1301-held.txt"
cat "$RUN_DIR/evidence/tc-1301-held.txt"
```

**Then** exactly one `caffeinate` child of that runner holds the Mac awake — verify: `python3 -c 'import os,sys; runner=open(os.environ["RUN_DIR"]+"/evidence/tc-1301-runner-pid.txt").read().split(); rows=[l for l in open(os.environ["RUN_DIR"]+"/evidence/tc-1301-held.txt") if l.strip()]; print(len(rows), rows[0].split()[0] if rows else "")'` prints one pid, and `ps -o ppid= -p <that pid>` prints the runner pid  
**And** its argv is `caffeinate -i -m -s -w <runner pid>` — verify: `ps -o command= -p "$(cut -d' ' -f1 "$RUN_DIR/evidence/tc-1301-held.txt")"` prints `caffeinate -i -m -s -w <runner pid>`  

**When** the User pauses the Factory by recording `paused: true` — verify: `printf '{"paused": true}' > "$FACTORY_HOME/gate/state/.factory/control.json"`  
**And** one more loop has run  
```bash
sleep 65
pgrep -fl "caffeinate -i -m -s -w" > "$RUN_DIR/evidence/tc-1301-released.txt" || true
cat "$RUN_DIR/evidence/tc-1301-released.txt"
```

**Then** the holder is gone — verify: `! pgrep -f "caffeinate -i -m -s -w $(cat "$RUN_DIR/evidence/tc-1301-runner-pid.txt")"` exits 0  
**And** the runner still runs — verify: `ps -p "$(cat "$RUN_DIR/evidence/tc-1301-runner-pid.txt")"` lists it  

**When** the User resumes the Factory and one more loop has run  
```bash
printf '{"paused": false}' > "$FACTORY_HOME/gate/state/.factory/control.json"
sleep 65
pgrep -fl "caffeinate -i -m -s -w" > "$RUN_DIR/evidence/tc-1301-reheld.txt"
```

**Then** one holder runs again — verify: `pgrep -f "caffeinate -i -m -s -w $(cat "$RUN_DIR/evidence/tc-1301-runner-pid.txt")"` prints one pid  

**When** the runner stops  
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1301-runner-pid.txt")"
sleep 2
pgrep -fl "caffeinate -i -m -s -w" > "$RUN_DIR/evidence/tc-1301-stopped.txt" || true
```

**Then** `caffeinate` ended with it — verify: `! pgrep -f "caffeinate -i -m -s -w $(cat "$RUN_DIR/evidence/tc-1301-runner-pid.txt")"` exits 0  
**And** the runner log shows no power failure — verify: `grep -c "not held awake" "$RUN_DIR/evidence/runner.log" || true` prints `0`  

**Cleanup**:
```bash
rm -rf "$FACTORY_HOME"
rm -f "$RUN_DIR/evidence/tc-1301-runner-pid.txt" "$RUN_DIR/evidence/tc-1301-held.txt" \
  "$RUN_DIR/evidence/tc-1301-released.txt" "$RUN_DIR/evidence/tc-1301-reheld.txt" \
  "$RUN_DIR/evidence/tc-1301-stopped.txt"
```
