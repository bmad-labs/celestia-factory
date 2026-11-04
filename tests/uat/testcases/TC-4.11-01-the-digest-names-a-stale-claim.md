# TC-4.11-01: The digest names a stale claim, and the Delivery Manager hears of it once

Proves Story 4.11 acceptance criteria 1 and 2 (`epics.md:1452-1457`, AD-12 `:365`): 15 awake minutes after
the newest `health.digest`, one `loop` writes a second digest that names a Story claimed 35 minutes ago with
no Dev Agent session, writes one `health` `inbox.item` that points at that digest, and rings the Delivery
Manager's bell once.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-14/`), 8/8 checks

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and a tmux pane registered as
`delivery-manager` so the runner has a session to wake. The seeded records are written between two runner
starts, because the write journal is read once per process: a `.factory/` path the journal does not name is
moved to `archive/rejected/` by the loop's state commit. No real GitHub, keychain, product repo or User tmux
server is touched, and no window is read, so the case needs no `cua-vm` (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The installed deploy carries `run_health_digest_usecase.py` (verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); test -f "$FACTORY_HOME/runtime/$deploy/celestia/modules/clocks/usecases/run_health_digest_usecase.py"; echo $?` prints `0`; an older deploy prints `1`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.11-01: one new digest, one `health` item, one wake

**Priority**: Critical
**Design Ref**: AD-12 `:365` (every 15 minutes, wake only on a problem); `modules.md:99`;
`shared/domain/rules/health_digest.py` `stale_claims`, `digest_due`, `digest_record`, `digest_item`;
`modules/clocks/usecases/run_health_digest_usecase.py`; `02-factory-records/health.digest.md`;
`02-factory-records/inbox.item.md` (`health`); FR-27

**Given** a fresh harness home, a digest 20 awake minutes old, an open Lab, and a Story claimed 35 minutes  
ago with no Dev Agent session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4111-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4111-harness.txt"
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


def stamp(minutes_ago):
    return (now - timedelta(minutes=minutes_ago)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def write(relative, rows):
    path = state / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


write("labs.jsonl", [{
    "id": "0199a6f0-0411-7000-8000-000000000411", "time": stamp(120), "agent": "delivery-manager",
    "kind": "lab.created", "request_id": "delivery-manager:lab:4111",
    "lab_id": "lab-1", "work_unit": "epic-4", "term_set": "default",
    "lab_name": "Sumeru", "dev_name": "Alhaitham", "validator_name": "Kaveh", "port_base": 4100,
}])
write("runs/4-11/state.jsonl", [{
    "id": "0199a6f0-0412-7000-8000-000000000412", "time": stamp(35), "agent": "delivery-manager",
    "kind": "run.state-changed", "request_id": "delivery-manager:run:4-11:claimed:1",
    "story_id": "4-11", "from": None, "to": "claimed", "lab_id": "lab-1",
    "sha": "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b", "lab_loop": 0, "review_cycle": 0,
}])
write("health.jsonl", [{
    "id": "0199a6f0-0413-7000-8000-000000000413", "time": stamp(20), "agent": "runner",
    "kind": "health.digest", "request_id": "runner:health:uat-4111", "ok": True, "problems": [],
}])
print("seeded", sorted(path.relative_to(state).as_posix() for path in state.rglob("*.jsonl")))
PY
for path in labs.jsonl runs/4-11/state.jsonl health.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-4111-health-before.jsonl"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
DM_PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4111-dm)
sleep 2
DM_PANE_PID=$(tmux -L celestia list-panes -t "$DM_PANE_ID" -F '#{pane_pid}')
echo "dm_pane=$DM_PANE_ID dm_pid=$DM_PANE_PID" > "$RUN_DIR/evidence/tc-4111-pane.txt"
SESSION_PID="$DM_PANE_PID" python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4111-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4111-session.txt"
python3 -c 'import json,sys; print(sorted(s["agent_id"] for s in json.load(open(sys.argv[1]))["sessions"]))' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4111-sessions-before.txt"
cat "$RUN_DIR/evidence/tc-4111-sessions-before.txt"
test ! -s "$FACTORY_HOME/registry/doorbell/delivery-manager.bell"
echo "bell_empty_exit=$?" > "$RUN_DIR/evidence/tc-4111-bell-before.txt"
cat "$RUN_DIR/evidence/tc-4111-bell-before.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-4111-harness-2.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4111-harness-2.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4111-harness-2.txt"` prints `3`  
**And** one digest exists before the run, and it is clean — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; print(len(rows), rows[0]["ok"])' "$RUN_DIR/evidence/tc-4111-health-before.jsonl"` prints `1 True`  
**And** the Delivery Manager was registered before the run — verify: `cat "$RUN_DIR/evidence/tc-4111-sessions-before.txt"` prints `['delivery-manager']`  
**And** its bell was empty before the run — verify: `cat "$RUN_DIR/evidence/tc-4111-bell-before.txt"` prints `bell_empty_exit=0`  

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
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-4111-health-after.jsonl"
cp "$STATE/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-4111-dm-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-4111-dm-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
digests = [row for row in (json.loads(line) for line in open(evidence / "tc-4111-health-after.jsonl", encoding="utf-8") if line.strip()) if row["kind"] == "health.digest"]
items = [row for row in (json.loads(line) for line in open(evidence / "tc-4111-dm-inbox.jsonl", encoding="utf-8") if line.strip())] if (evidence / "tc-4111-dm-inbox.jsonl").exists() else []
bell = (evidence / "tc-4111-dm-bell.txt").read_text(encoding="utf-8") if (evidence / "tc-4111-dm-bell.txt").exists() else ""
health_items = [item for item in items if item["item"] == "health"]
newest = digests[-1]
print("digests:", len(digests))
print("newest ok:", newest["ok"], "problems:", [(p["check"], p["subject"]) for p in newest["problems"]])
print("health items:", len(health_items), "ref matches:", bool(health_items) and health_items[-1]["ref"] == newest["id"])
print("bell wake lines:", len([line for line in bell.splitlines() if "factory-wake" in line]))
assert len(digests) == 2, "one new digest, so the clock moved once"
assert newest["ok"] is False
assert [(p["check"], p["subject"]) for p in newest["problems"]] == [("stale-claim", "4-11")]
assert len(health_items) == 1 and health_items[0]["ref"] == newest["id"] and health_items[0]["to"] == "delivery-manager"
assert any("factory-wake" in line for line in bell.splitlines()), "the Delivery Manager was woken"
PY
```  
**Then** one new digest landed, and the clock moved once — verify: the python block prints `digests: 2`  
**And** it names the stale claim on Story `4-11` and is not `ok` — verify: the block prints `newest ok: False problems: [('stale-claim', '4-11')]`  
**And** the Delivery Manager has exactly one `health` item, and it names the digest — verify: the block prints `health items: 1 ref matches: True`  
**And** the Delivery Manager's bell holds a wake line — verify: the block prints `bell wake lines: 1` or more, and its own assertion passes  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4111-dm 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
