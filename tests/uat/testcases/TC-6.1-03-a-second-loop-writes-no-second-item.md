# TC-6.1-03: A second loop at the same plan writes no second item

Proves Story 6.1 acceptance criterion 3's repeat clause (`epics.md:1695-1697`, FR-13, D25): one ready
work unit gets one `notice`, and the next 60 s loop finds the item by `runner:release:<unit>:<n>` and writes
nothing, so the DM is not woken again and no second issue opens.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds a
plan whose one unit `epic-6` is done. Two ticks of the runner's 60 s loop run on the same plan; the
stand-in `gh` logs every call.

**Harness gate**: Control YES — the case drives the real runner's loop and a scratch `git` origin on the
VM; no desktop click is needed. Observation YES — it reads the DM's `inbox.jsonl` and the stand-in `gh`
call log, never the product's own report. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.1-03: the repeat at one plan appends no second notice and opens no issue

**Priority**: High
**Design Ref**: `modules/delivery/usecases/announce_release_usecase.py` `_announce` and its
`find_by_request_id` guard; `shared/domain/rules/inbox.py` `notice`; D25; FR-13

**Given** a harness home and a `staging` plan whose unit `epic-6` is done  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6103-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-6103
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q staging
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
cat > "$SCRATCH/$PLAN" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The login and sign-up Stories share one design.
stories:
  - id: 6-1
    unit: epic-6
    title: The login form
    kind: feature
    depends_on: []
    touches:
      - src/auth/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-13
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
YAML
printf -- "---\nstatus: 'done'\n---\n" > "$SCRATCH/.ai-aftifacts/implementation-artifacts/spec-6-1-login.md"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "6-1: one ready unit"
git -C "$SCRATCH" push -q origin staging
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6103-harness.txt"` prints `1`)  

**When** one 60 s loop announces the unit  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
for _ in $(seq 1 25); do
  test -s "$FACTORY/agents/delivery-manager/inbox.jsonl" && break
  sleep 5
done
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-6103-first.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in
        (pathlib.Path(sys.argv[1]) / "agents/delivery-manager/inbox.jsonl").read_text(encoding="utf-8").splitlines()]
notices = [row for row in rows if row.get("item") == "notice"]
print("notices", len(notices))
print("id", notices[-1]["request_id"] if notices else "none")
PY
cat "$RUN_DIR/evidence/tc-6103-first.txt"
```  
**Then** one notice is on file (verify: `grep -c '^notices 1$' "$RUN_DIR/evidence/tc-6103-first.txt"` prints `1`)  
**And** its request id names the unit (verify: `grep -c '^id runner:release:epic-6:1$' "$RUN_DIR/evidence/tc-6103-first.txt"` prints `1`)  

**When** a second 60 s loop runs on the same plan  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sleep 75
python3 - "$FACTORY" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-6103-again.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in
        (pathlib.Path(sys.argv[1]) / "agents/delivery-manager/inbox.jsonl").read_text(encoding="utf-8").splitlines()]
notices = [row for row in rows if row.get("item") == "notice"]
calls = [json.loads(line) for line in pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").splitlines()]
creates = [call for call in calls if call["argv"][:2] == ["issue", "create"]]
print("notices", len(notices))
print("ids", ",".join(row["request_id"] for row in notices))
print("creates", len(creates))
PY
cat "$RUN_DIR/evidence/tc-6103-again.txt"
```  
**Then** the inbox still holds one notice (verify: `grep -c '^notices 1$' "$RUN_DIR/evidence/tc-6103-again.txt"` prints `1`)  
**And** it is the same item (verify: `grep -c '^ids runner:release:epic-6:1$' "$RUN_DIR/evidence/tc-6103-again.txt"` prints `1`)  
**And** no issue was opened (verify: `grep -c '^creates 0$' "$RUN_DIR/evidence/tc-6103-again.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6103
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
