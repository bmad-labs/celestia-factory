# TC-4.11-02: A clean digest wakes nobody

Proves Story 4.11 acceptance criterion 4 (`epics.md:1459-1460`, AD-12 `:365`): 15 awake minutes after the
newest digest, a `loop` writes a second `health.digest` with `ok: true` and names no problem, so the
Delivery Manager gets no item and no wake.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-14/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`delivery-manager`, so a wake would have a session to reach and its absence means something. The seeded
records are written between two runner starts, because the write journal is read once per process. The
harness's `gh` stand-in answers an empty check-run list, so no `staging-failing` problem can appear. No real
GitHub, keychain, product repo or User tmux server is touched, and no window is read (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The installed deploy carries `run_health_digest_usecase.py` (verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); test -f "$FACTORY_HOME/runtime/$deploy/celestia/modules/clocks/usecases/run_health_digest_usecase.py"; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.11-02: a clean digest writes one record and rings nobody

**Priority**: Critical
**Design Ref**: AD-12 `:365` (wake only on a problem); `shared/domain/rules/health_digest.py`
`digest_record`, `new_problems`; `modules/clocks/usecases/run_health_digest_usecase.py`;
`02-factory-records/health.digest.md`; FR-27

**Given** a fresh harness home, a digest 20 awake minutes old, and nothing wrong in the Factory  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4112-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4112-harness.txt"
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
    "id": "0199a6f0-0421-7000-8000-000000000421",
    "time": (now - timedelta(minutes=20)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    "agent": "runner", "kind": "health.digest", "request_id": "runner:health:uat-4112",
    "ok": True, "problems": [],
}
path.write_text(json.dumps(row) + "\n", encoding="utf-8")
print("seeded health.jsonl")
PY
grep -qx "health.jsonl" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "health.jsonl" >> "$FACTORY_HOME/registry/write-journal.txt"
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-4112-health-before.jsonl"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
DM_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4112-dm)
sleep 2
DM_PANE_PID=$(tmux -L celestia list-panes -t "$DM_PANE_ID" -F '#{pane_pid}')
echo "dm_pane=$DM_PANE_ID dm_pid=$DM_PANE_PID" > "$RUN_DIR/evidence/tc-4112-pane.txt"
SESSION_PID="$DM_PANE_PID" python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4112-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4112-session.txt"
python3 -c 'import json,sys; print(sorted(s["agent_id"] for s in json.load(open(sys.argv[1]))["sessions"]))' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4112-sessions-before.txt"
cat "$RUN_DIR/evidence/tc-4112-sessions-before.txt"
test ! -s "$FACTORY_HOME/registry/doorbell/delivery-manager.bell"
echo "bell_empty_exit=$?" > "$RUN_DIR/evidence/tc-4112-bell-before.txt"
cat "$RUN_DIR/evidence/tc-4112-bell-before.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-4112-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4112-harness-2.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4112-harness-2.txt"` prints `3`  
**And** one clean digest exists before the run — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows), rows[0]["ok"])' "$RUN_DIR/evidence/tc-4112-health-before.jsonl"` prints `1 True`  
**And** the Delivery Manager was registered before the run, with an empty bell — verify: `cat "$RUN_DIR/evidence/tc-4112-sessions-before.txt"` prints `['delivery-manager']` and `cat "$RUN_DIR/evidence/tc-4112-bell-before.txt"` prints `bell_empty_exit=0`  

**When** the `loop` runs with 20 awake minutes since that digest  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory"
for _ in $(seq 1 40); do
  python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; raise SystemExit(0 if len(rows) >= 2 else 1)' \
    "$STATE/health.jsonl" 2>/dev/null && break
  sleep 5
done
sleep 10
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-4112-health-after.jsonl"
cp "$STATE/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-4112-dm-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-4112-dm-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
digests = [row for row in (json.loads(line) for line in open(evidence / "tc-4112-health-after.jsonl", encoding="utf-8") if line.strip()) if row["kind"] == "health.digest"]
inbox = evidence / "tc-4112-dm-inbox.jsonl"
items = [json.loads(line) for line in open(inbox, encoding="utf-8") if line.strip()] if inbox.exists() else []
bell_path = evidence / "tc-4112-dm-bell.txt"
bell = bell_path.read_text(encoding="utf-8") if bell_path.exists() else ""
newest = digests[-1]
print("digests:", len(digests))
print("newest ok:", newest["ok"], "problems:", newest["problems"])
print("health items:", len([item for item in items if item["item"] == "health"]))
print("bell wake lines:", len([line for line in bell.splitlines() if "factory-wake" in line]))
assert len(digests) == 2, "the clean digest landed and the clock moved once"
assert newest["ok"] is True and newest["problems"] == []
assert [item for item in items if item["item"] == "health"] == []
assert not any("factory-wake" in line for line in bell.splitlines()), "no wake for a clean digest"
PY
```  
**Then** one new digest landed — verify: the python block prints `digests: 2`  
**And** it is clean — verify: the block prints `newest ok: True problems: []`  
**And** the Delivery Manager has no `health` item — verify: the block prints `health items: 0`  
**And** nobody was woken — verify: the block prints `bell wake lines: 0` and its own assertion passes  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4112-dm 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
