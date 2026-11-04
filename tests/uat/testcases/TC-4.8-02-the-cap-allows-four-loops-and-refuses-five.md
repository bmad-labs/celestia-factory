# TC-4.8-02: Three Lab loops claim a fourth, four refuse, and a parked Story still resumes

Proves Story 4.8 acceptance criteria 2 and 4 (`epics.md:1395-1396`, `designs/README.md:175`,
`configuration.md:84`): at `lab_loop` 3 the claim is allowed and records 4 — the one replan — at
`lab_loop` 4 it is refused `CF413` naming the Lab loops and the rescue Escalation with nothing appended,
and a `parked` Story at 4 resumes with its count unchanged.

The refusal is the cap, not a note a model may ignore: every claim refusal lives in `can_claim`, and
`CF413`'s message names the failed check (`error-codes.md:40`).

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-09/`), 5/5 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`, the plan
the runner reads, and the case's own shell registered as `delivery-manager`. Each check re-seeds the one
run log, because `celestia run set` is its only writer. No real GitHub, keychain, product repo or User
tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.8-02: the cap allows the fourth loop, refuses the fifth, and lets a resume through

**Priority**: Critical
**Design Ref**: `shared/domain/rules/can_claim.py`; `shared/domain/constants/timings.py:10-11`;
`shared/domain/entities/run.py:45-46`; `designs/README.md:163,169,175`; `error-codes.md:40`;
`configuration.md:84`; `epics.md` Story 4.8; FR-8

**Given** a fresh harness home whose runner answers, the plan holding Story `4-8`, and a DM shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4802-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4802-harness.txt"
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
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4802-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4802-session.txt"
```
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4802-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4802-harness.txt"` prints `1`)  
**And** the plan the runner reads holds Story `4-8` (verify: `grep -c '^  - id: 4-8$' "$PLAN/factory-plan.yaml"` prints `1`)  

**When** the DM claims Story `4-8` from `building` at three loops, at four loops, and from `parked` at four  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
python3 - > "$RUN_DIR/evidence/tc-4802-checks.txt" 2>&1 <<'PY'
import json, os, pathlib, subprocess

home = pathlib.Path(os.environ["FACTORY_HOME"])
state = home / "gate/state/.factory/runs/4-8/state.jsonl"
evidence = pathlib.Path(os.environ["RUN_DIR"]) / "evidence"
BASE = "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"


def seed(state_name, lab_loop):
    state.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"id": "0199a6f0-0480-7000-8000-000000000480", "time": "2026-11-04T08:00:00.000Z",
         "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "uat:4802:claimed",
         "story_id": "4-8", "from": None, "to": "claimed", "lab_id": "lab-1", "sha": BASE,
         "lab_loop": 0, "review_cycle": 0},
        {"id": "0199a6f0-0481-7000-8000-000000000481", "time": "2026-11-04T08:05:00.000Z",
         "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": f"uat:4802:{state_name}",
         "story_id": "4-8", "from": "claimed", "to": state_name, "lab_id": "lab-1",
         "lab_loop": lab_loop, "review_cycle": 0},
    ]
    state.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def claim(tag, request_id):
    params = {"request_id": request_id, "story_id": "4-8", "to": "claimed", "lab_id": "lab-1"}
    done = subprocess.run(["celestia", "run", "set"], input=json.dumps(params),
                          capture_output=True, text=True)
    (evidence / f"tc-4802-{tag}.json").write_text(done.stdout, encoding="utf-8")
    answer = json.loads(done.stdout)
    rows = [json.loads(line) for line in state.read_text(encoding="utf-8").splitlines()]
    return done.returncode, answer, rows


# 1. Three Lab loops spent: this claim is the fourth loop and the one replan.
seed("building", 3)
code, answer, rows = claim("at-three", "delivery-manager:run:4-8:replan")
print("at-three", code, rows[-1]["from"], rows[-1]["to"], rows[-1]["lab_loop"], sep=" ")

# 2. Four Lab loops spent: the cap refuses and appends nothing.
seed("building", 4)
code, answer, rows = claim("at-four", "delivery-manager:run:4-8:rescue")
print("at-four", code, answer["code"], "has spent 4 Lab loops" in answer["message"],
      "rescue" in answer["message"], len(rows), sep=" ")

# 3. A parked Story at four loops resumes and keeps its count.
seed("parked", 4)
code, answer, rows = claim("parked", "delivery-manager:run:4-8:resume")
print("parked", code, rows[-1]["from"], rows[-1]["to"], rows[-1]["lab_loop"], sep=" ")
PY
cat "$RUN_DIR/evidence/tc-4802-checks.txt"
```  
**Then** the claim at three loops is allowed and records the fourth loop — verify: `grep -c '^at-three 0 building claimed 4$' "$RUN_DIR/evidence/tc-4802-checks.txt"` prints `1`  
**And** the claim at four loops is refused `CF413`, names the loops spent and the rescue Escalation, and appends nothing — verify: `grep -c '^at-four 3 CF413 True True 2$' "$RUN_DIR/evidence/tc-4802-checks.txt"` prints `1`  
**And** the parked Story at four loops is allowed and keeps `lab_loop` 4 — verify: `grep -c '^parked 0 parked claimed 4$' "$RUN_DIR/evidence/tc-4802-checks.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
