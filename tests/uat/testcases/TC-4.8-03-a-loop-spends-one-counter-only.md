# TC-4.8-03: A validation failure spends a Lab loop, a review send-back spends a Review Cycle

Proves Story 4.8 acceptance criteria 2 and the counter half of 1 (`designs/README.md:169,171`,
`shared/domain/entities/run.py:45-46`): a `validating → claimed` re-dispatch records `lab_loop` +1 and
leaves `review_cycle`, a `reviewing → claimed` records `review_cycle` +1 and leaves `lab_loop`, and a
`claimed → building` boot after either keeps both counts.

A `claimed` run always dispatches its own Dev Agent: `SetRunStateUseCase._dispatch` sends it after the
claim record, and `ReconcileRunsUseCase` sends it again every loop while no live Dev Agent session holds
the Story. The boot therefore cannot come from a pane the dispatch replaces — the pane takes the session
id the claim's dispatch launched, and the `factory-exec` lock that session holds is what the runner reads
as live (`shared/domain/rules/live_session.py`).

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-10/`), 6/6 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`, the plan
the runner reads, the case's own shell registered as `delivery-manager`, and one empty pane that adopts
the `lab-1-dev` session id the claim's dispatch launched, so the boot moves the run from a session the
runner counts live. Each check re-seeds the run log, because `celestia run set` is its only writer. No
real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.8-03: one counter moves and the other stays

**Priority**: Critical
**Design Ref**: `shared/domain/entities/run.py:43-46` (`LAB_LOOP_MOVES`, `REVIEW_CYCLE_MOVES`);
`designs/README.md:167-171`; `epics.md` Story 4.8; FR-8

**Given** a fresh harness home whose runner answers, the plan holding Story `4-8`, a DM shell, and an
empty pane for the Dev Agent's boot  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4803-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4803-harness.txt"
. "$HARNESS/env.sh"
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$PLAN"
cat > "$PLAN/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The Lab, the Validator and the app under test share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-8
    unit: epic-4
    title: Lab loops, replan and rescue
    kind: feature
    depends_on: []
    touches: ["src/loop/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-8
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Lab loops, replan and rescue\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-8-lab-loops.md"
grep -qx 'runs/4-8/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/4-8/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4803)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4803-pane.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4803-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4803-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4803-harness.txt"` prints `3`)  
**And** the DM session is registered (verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print(sorted(s["agent_id"] for s in rows))' "$FACTORY_HOME/registry/sessions.json"` prints `['delivery-manager']`)  
**And** the pane's id and pid are kept for the boot (verify: `grep -cE '^pane=%[0-9]+ pid=[0-9]+$' "$RUN_DIR/evidence/tc-4803-pane.txt"` prints `1`)  

**When** the DM re-dispatches a failed validation and then a review send-back, the pane takes the Dev
Agent session the dispatch launched, and that session boots the claim  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
python3 - > "$RUN_DIR/evidence/tc-4803-checks.txt" 2>&1 <<'PY'
import json, os, pathlib, subprocess

home = pathlib.Path(os.environ["FACTORY_HOME"])
state = home / "gate/state/.factory/runs/4-8/state.jsonl"
evidence = pathlib.Path(os.environ["RUN_DIR"]) / "evidence"
BASE = "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"


def seed(state_name, lab_loop, review_cycle):
    state.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"id": "0199a6f0-0480-7000-8000-000000000480", "time": "2026-11-04T08:00:00.000Z",
         "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "uat:4803:claimed",
         "story_id": "4-8", "from": None, "to": "claimed", "lab_id": "lab-1", "sha": BASE,
         "lab_loop": 0, "review_cycle": 0},
        {"id": "0199a6f0-0481-7000-8000-000000000481", "time": "2026-11-04T08:05:00.000Z",
         "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": f"uat:4803:{state_name}",
         "story_id": "4-8", "from": "claimed", "to": state_name, "lab_id": "lab-1",
         "lab_loop": lab_loop, "review_cycle": review_cycle},
    ]
    state.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def claim(tag, request_id):
    params = {"request_id": request_id, "story_id": "4-8", "to": "claimed", "lab_id": "lab-1"}
    done = subprocess.run(["celestia", "run", "set"], input=json.dumps(params),
                          capture_output=True, text=True)
    (evidence / f"tc-4803-{tag}.json").write_text(done.stdout, encoding="utf-8")
    rows = [json.loads(line) for line in state.read_text(encoding="utf-8").splitlines()]
    return done.returncode, rows[-1]


# 1. A failed validation: one Lab loop, the Review Cycles stay.
seed("validating", 1, 2)
code, row = claim("validating", "delivery-manager:run:4-8:validating:1")
print("validating", code, row["from"], row["to"], row["lab_loop"], row["review_cycle"], sep=" ")

# 2. A review send-back: one Review Cycle, the Lab loops stay.
seed("reviewing", 2, 2)
code, row = claim("reviewing", "delivery-manager:run:4-8:reviewing:1")
print("reviewing", code, row["from"], row["to"], row["lab_loop"], row["review_cycle"], sep=" ")
PY
cat "$RUN_DIR/evidence/tc-4803-checks.txt"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4803-pane.txt")
PANE_PID=$(sed -n 's/^pane=[^ ]* pid=\([0-9]*\)$/\1/p' "$RUN_DIR/evidence/tc-4803-pane.txt")
# The claim's dispatch launches the runner's own Dev Agent, and the loop's retry launches it when the
# claim's dispatch was refused. The pane takes that session's id once the launch settles: the
# `factory-exec` lock the launch holds is what the runner reads as live, so no later loop re-dispatches
# the Story and no launch replaces the pane.
LAUNCHED=""
for _ in $(seq 1 90); do
  LAUNCHED=$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); s=[x["session_id"] for x in d["sessions"] if x["agent_id"]=="lab-1-dev"]; print(s[0] if s else "")' \
    "$FACTORY_HOME/registry/sessions.json")
  test -n "$LAUNCHED" && break
  sleep 1
done
echo "launched=$LAUNCHED" > "$RUN_DIR/evidence/tc-4803-launched.txt"
SESSION_ID="$LAUNCHED" SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" 4-8 \
  >> "$RUN_DIR/evidence/tc-4803-session.txt" 2>&1
python3 - "$FACTORY_HOME/registry/locks/$LAUNCHED.lock" > "$RUN_DIR/evidence/tc-4803-lock.txt" 2>&1 <<'PY'
import fcntl, os, sys

descriptor = os.open(sys.argv[1], os.O_RDONLY)
try:
    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print("locked=1")
else:
    print("locked=0")
PY
cat "$RUN_DIR/evidence/tc-4803-launched.txt" "$RUN_DIR/evidence/tc-4803-lock.txt"
# 3. The Dev Agent boots the claim and both counts stay.
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-8/state.jsonl" <<'PY'
import json, sys

BASE = "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"
rows = [
    {"id": "0199a6f0-0480-7000-8000-000000000480", "time": "2026-11-04T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "uat:4803:claimed",
     "story_id": "4-8", "from": None, "to": "claimed", "lab_id": "lab-1", "sha": BASE,
     "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0481-7000-8000-000000000481", "time": "2026-11-04T08:05:00.000Z",
     "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "uat:4803:claimed-again",
     "story_id": "4-8", "from": "claimed", "to": "claimed", "lab_id": "lab-1",
     "lab_loop": 4, "review_cycle": 3},
]
open(sys.argv[1], "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
PY
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
cat > "$RUN_DIR/tc-4803-boot.json" <<'JSON'
{"request_id": "lab-1-dev:run:4-8:building", "story_id": "4-8", "to": "building"}
JSON
cat > "$RUN_DIR/tc-4803-boot.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" run set < "$RUN_DIR/tc-4803-boot.json" > "$RUN_DIR/evidence/tc-4803-boot.json" 2>&1
echo "boot_exit=\$?" > "$RUN_DIR/evidence/tc-4803-boot.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4803-boot.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4803-boot.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4803-boot.exit" "$RUN_DIR/evidence/tc-4803-boot.json"
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; r=rows[-1]; print("boot", r["agent"], r["from"], r["to"], r["lab_loop"], r["review_cycle"])' \
  "$FACTORY_HOME/gate/state/.factory/runs/4-8/state.jsonl" > "$RUN_DIR/evidence/tc-4803-boot.txt"
cat "$RUN_DIR/evidence/tc-4803-boot.txt"
```  
**Then** a failed validation records `lab_loop` 2 and keeps `review_cycle` 2 — verify: `grep -c '^validating 0 validating claimed 2 2$' "$RUN_DIR/evidence/tc-4803-checks.txt"` prints `1`  
**And** a review send-back records `review_cycle` 3 and keeps `lab_loop` 2 — verify: `grep -c '^reviewing 0 reviewing claimed 2 3$' "$RUN_DIR/evidence/tc-4803-checks.txt"` prints `1`  
**And** the pane took the `lab-1-dev` session id the claim's dispatch launched — verify: `grep -cE '^launched=[0-9a-f-]{36}$' "$RUN_DIR/evidence/tc-4803-launched.txt"` prints `1`  
**And** the runner's lock for that session is held, so no loop re-dispatches the Story — verify: `cat "$RUN_DIR/evidence/tc-4803-lock.txt"` prints `locked=1`  
**And** the Dev Agent's boot answered `ok` — verify: `cat "$RUN_DIR/evidence/tc-4803-boot.exit"` prints `boot_exit=0`  
**And** the `claimed → building` record keeps `lab_loop` 4 and `review_cycle` 3 — verify: `grep -c '^boot lab-1-dev claimed building 4 3$' "$RUN_DIR/evidence/tc-4803-boot.txt"` prints `1`  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4803 2>/dev/null || true
rm -f "$RUN_DIR/tc-4803-boot.sh" "$RUN_DIR/tc-4803-boot.json" "$RUN_DIR"/evidence/tc-4803-*.json
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
