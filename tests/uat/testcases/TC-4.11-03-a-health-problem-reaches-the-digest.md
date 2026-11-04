# TC-4.11-03: A `registry/health.json` problem reaches the digest, the inbox and the bell

Proves Story 4.11 acceptance criteria 1 and 2 (`epics.md:1452-1457`) for the fifth check: an open
`registry/health.json` problem, here `sync:main-staging`, is recorded by the digest as one `health-problem`
whose subject is that key, and the Delivery Manager gets one `health` item and one wake. The digest only
reports the problem: `registry/health.json` keeps it open.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-14/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`delivery-manager`. The health problem is seeded between two runner starts, because the runner rewrites
`registry/health.json` at start (it closes `timer:*` problems of entries it does not run) and reads the write
journal once per process. No real GitHub, keychain, product repo or User tmux server is touched, and no
window is read (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The installed deploy carries `run_health_digest_usecase.py` (verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); test -f "$FACTORY_HOME/runtime/$deploy/celestia/modules/clocks/usecases/run_health_digest_usecase.py"; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.11-03: one `health-problem`, one item, one wake, and the problem stays open

**Priority**: Critical
**Design Ref**: `shared-domain.md:109` (`HealthProblemRepository`, `registry/health.json`);
`shared/domain/rules/health_digest.py` `recorded_problems`, `digest_item`;
`modules/clocks/usecases/run_health_digest_usecase.py`; `02-factory-records/health.digest.md`
(`health-problem`); FR-27

**Given** a fresh harness home, a digest 20 awake minutes old, and `registry/health.json` holding  
`sync:main-staging`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4113-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4113-harness.txt"
. "$HARNESS/env.sh"
pkill -f "runner_app.py --home /tmp/cfuat-37" || true
for _ in $(seq 1 20); do pgrep -f "runner_app.py --home /tmp/cfuat-37" >/dev/null || break; sleep 1; done
STATE="$FACTORY_HOME/gate/state/.factory"
python3 - "$STATE" "$FACTORY_HOME/registry/health.json" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

state, health = Path(sys.argv[1]), Path(sys.argv[2])
now = datetime.now(UTC)
path = state / "health.jsonl"
path.parent.mkdir(parents=True, exist_ok=True)
digest = {
    "id": "0199a6f0-0431-7000-8000-000000000431",
    "time": (now - timedelta(minutes=20)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    "agent": "runner", "kind": "health.digest", "request_id": "runner:health:uat-4113",
    "ok": True, "problems": [],
}
path.write_text(json.dumps(digest) + "\n", encoding="utf-8")
health.parent.mkdir(parents=True, exist_ok=True)
health.write_text(json.dumps({
    "problems": [{
        "key": "sync:main-staging",
        "message": "main does not merge into staging; CF609",
        "since": (now - timedelta(hours=1)).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    }],
    "updated_at": now.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
}, indent=2), encoding="utf-8")
print("seeded health.jsonl and registry/health.json")
PY
grep -qx "health.jsonl" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "health.jsonl" >> "$FACTORY_HOME/registry/write-journal.txt"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
DM_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4113-dm)
sleep 2
DM_PANE_PID=$(tmux -L celestia list-panes -t "$DM_PANE_ID" -F '#{pane_pid}')
echo "dm_pane=$DM_PANE_ID dm_pid=$DM_PANE_PID" > "$RUN_DIR/evidence/tc-4113-pane.txt"
SESSION_PID="$DM_PANE_PID" python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4113-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4113-session.txt"
python3 -c 'import json,sys; print(sorted(s["agent_id"] for s in json.load(open(sys.argv[1]))["sessions"]))' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4113-sessions-before.txt"
cat "$RUN_DIR/evidence/tc-4113-sessions-before.txt"
test ! -s "$FACTORY_HOME/registry/doorbell/delivery-manager.bell"
echo "bell_empty_exit=$?" > "$RUN_DIR/evidence/tc-4113-bell-before.txt"
cat "$RUN_DIR/evidence/tc-4113-bell-before.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-4113-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4113-harness-2.txt"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-4113-health-json-before.json"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4113-harness-2.txt"` prints `3`  
**And** the runner kept the problem open — verify: `python3 -c 'import json,sys; print([p["key"] for p in json.load(open(sys.argv[1]))["problems"]])' "$FACTORY_HOME/registry/health.json"` prints `['sync:main-staging']`  
**And** the Delivery Manager was registered before the run, with an empty bell — verify: `cat "$RUN_DIR/evidence/tc-4113-sessions-before.txt"` prints `['delivery-manager']` and `cat "$RUN_DIR/evidence/tc-4113-bell-before.txt"` prints `bell_empty_exit=0`  

**When** the `loop` runs with 20 awake minutes since the seeded digest  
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
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-4113-health-after.jsonl"
cp "$STATE/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-4113-dm-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-4113-dm-bell.txt" 2>/dev/null || true
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-4113-health-json-after.json"
python3 - "$RUN_DIR/evidence" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
digests = [row for row in (json.loads(line) for line in open(evidence / "tc-4113-health-after.jsonl", encoding="utf-8") if line.strip()) if row["kind"] == "health.digest"]
inbox = evidence / "tc-4113-dm-inbox.jsonl"
items = [json.loads(line) for line in open(inbox, encoding="utf-8") if line.strip()] if inbox.exists() else []
bell_path = evidence / "tc-4113-dm-bell.txt"
bell = bell_path.read_text(encoding="utf-8") if bell_path.exists() else ""
problems = json.load(open(evidence / "tc-4113-health-json-after.json", encoding="utf-8"))["problems"]
newest = digests[-1]
health_items = [item for item in items if item["item"] == "health"]
print("digests:", len(digests))
print("newest problems:", [(p["check"], p["subject"]) for p in newest["problems"]])
print("health items:", len(health_items), "ref matches:", bool(health_items) and health_items[-1]["ref"] == newest["id"])
print("bell wake lines:", len([line for line in bell.splitlines() if "factory-wake" in line]))
print("health.json keys:", [problem["key"] for problem in problems])
assert len(digests) == 2, "the digest landed once"
assert [(p["check"], p["subject"]) for p in newest["problems"]] == [("health-problem", "sync:main-staging")]
assert len(health_items) == 1 and health_items[0]["ref"] == newest["id"]
assert any("factory-wake" in line for line in bell.splitlines()), "the Delivery Manager was woken"
assert [problem["key"] for problem in problems] == ["sync:main-staging"], "the digest closes nothing"
PY
```  
**Then** the digest names the problem and nobody else — verify: the block prints `newest problems: [('health-problem', 'sync:main-staging')]`  
**And** the Delivery Manager has one `health` item naming the digest — verify: the block prints `health items: 1 ref matches: True`  
**And** the Delivery Manager was woken — verify: the block prints `bell wake lines:` with a count of 1 or more  
**And** the problem is still open, because the digest only reports it — verify: the block prints `health.json keys: ['sync:main-staging']`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4113-dm 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
