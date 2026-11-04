# TC-4.11-04: A sleep does not age the digest

Proves Story 4.11 acceptance criterion 5 (`epics.md:1452`, AD-12 `:363-365`): the digest clock is awake time,
so a Mac that slept through the 15-minute window owes no digest when it wakes, and the next digest waits for
15 awake minutes.

**Status**: BLOCKED — the guest cannot sleep: `pmset sleepnow` is refused in `factory-lab` and `tart suspend`
comes back as a cold boot (`AGENTS.md` §15 "Known limits"), so the wake cannot be observed on the VM. The
awake-time skip has unit proof only:
`test_should_not_be_due_when_a_logged_sleep_covers_the_window` in
`modules/clocks/usecases/test_run_health_digest_usecase.py` seeds a digest 40 wall minutes old and 30 logged
`runner.sleep` minutes, and the digest is not due.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`delivery-manager`. A case that can sleep needs a host where `pmset sleepnow` is accepted, which the guest is
not. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The machine accepts `pmset sleepnow` (verify: `pmset -g` prints a settings block; on the VM the command is refused, which is why this case is BLOCKED)  
- [ ] The installed deploy carries `run_health_digest_usecase.py` (verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); test -f "$FACTORY_HOME/runtime/$deploy/celestia/modules/clocks/usecases/run_health_digest_usecase.py"; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.11-04: a 30-minute sleep leaves the digest not due

**Priority**: High
**Design Ref**: AD-12 `:363-365` (the record is the clock; clocks skip logged sleep);
`shared/domain/rules/health_digest.py` `digest_due`; `shared/api/impl/system_clock_api.py` `awake_since`;
`shared/domain/rules/sleep_gap.py` `intervals`; `02-factory-records/health.digest.md`; FR-27

**Given** a fresh harness home, a digest 12 awake minutes old, and the Delivery Manager registered  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4114-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4114-harness.txt"
. "$HARNESS/env.sh"
pkill -f "runner_app.py --home /tmp/cfuat-37" || true
for _ in $(seq 1 20); do pgrep -f "runner_app.py --home /tmp/cfuat-37" >/dev/null || break; sleep 1; done
STATE="$FACTORY_HOME/gate/state/.factory"
python3 - "$STATE" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

state = Path(sys.argv[1])
now = datetime.now(UTC)
path = state / "health.jsonl"
path.parent.mkdir(parents=True, exist_ok=True)
row = {
    "id": "0199a6f0-0441-7000-8000-000000000441",
    "time": (now - timedelta(minutes=12)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    "agent": "runner", "kind": "health.digest", "request_id": "runner:health:uat-4114",
    "ok": True, "problems": [],
}
path.write_text(json.dumps(row) + "\n", encoding="utf-8")
print("seeded health.jsonl")
PY
grep -qx "health.jsonl" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "health.jsonl" >> "$FACTORY_HOME/registry/write-journal.txt"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
DM_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4114-dm)
sleep 2
DM_PANE_PID=$(tmux -L celestia list-panes -t "$DM_PANE_ID" -F '#{pane_pid}')
SESSION_PID="$DM_PANE_PID" python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4114-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4114-session.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-4114-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4114-harness-2.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4114-harness-2.txt"` prints `3`  
**And** one clean digest exists — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows))' "$STATE/health.jsonl"` prints `1`  
**And** no digest was written before the sleep, because 12 awake minutes are under the 15-minute gate — verify: the same command still prints `1` right before `pmset sleepnow`  

**When** the Mac sleeps 30 minutes through the window and the runner's next `loop` runs after the wake  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory"
pmset sleepnow
sleep 1800
cp "$STATE/runner/sleeps.jsonl" "$RUN_DIR/evidence/tc-4114-sleeps.jsonl"
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-4114-health-at-wake.jsonl"
```  
**Then** the runner logged one `runner.sleep` interval of about 30 minutes — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows), rows[-1]["kind"])' "$RUN_DIR/evidence/tc-4114-sleeps.jsonl"` prints `1 runner.sleep`  
**And** no digest was written at the wake, because only 12 awake minutes passed — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows))' "$RUN_DIR/evidence/tc-4114-health-at-wake.jsonl"` prints `1`  

**When** the remaining awake minutes pass after the wake  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory"
for _ in $(seq 1 60); do
  python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; raise SystemExit(0 if len(rows) >= 2 else 1)' \
    "$STATE/health.jsonl" 2>/dev/null && break
  sleep 20
done
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-4114-health-after.jsonl"
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows), rows[-1]["ok"])' \
  "$RUN_DIR/evidence/tc-4114-health-after.jsonl"
```  
**Then** one more digest landed — verify: the last command prints `2 True`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4114-dm 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
