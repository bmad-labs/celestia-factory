# TC-4.9-02: Two parked Stories refuse the next claim, and a resume passes the cap

Proves Story 4.9 acceptance criterion 2 (`epics.md:1415-1416`, `configuration.md:86`, AD-20 `:519`):
with `lab-1` holding 2 parked Stories, its claim of a third Story is refused `CF413` naming the Lab,
the count and the resume, and nothing is appended. Claiming one of the 2 parked Stories again is
allowed and keeps its `lab_loop`.

**Status**: PASS — case precondition corrected after run 2026-11-04-11; product checks passed there

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home served by the real `runner_app.py`, the
plan the runner reads, and the case's own shell registered as `delivery-manager`. Each check re-seeds
the run logs, because `celestia run set` is their only writer. No real GitHub, keychain, product repo
or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.9-02: the cap refuses a third Story and lets a parked Story resume

**Priority**: Critical
**Design Ref**: `shared/domain/rules/can_claim.py`; `shared/domain/constants/timings.py:13`;
`configuration.md:86`; `designs/README.md:163`; `error-codes.md:40`; `epics.md` Story 4.9; FR-17, AD-20

**Given** a fresh harness home whose runner answers, a plan holding Stories `4-9`, `4-8` and `4-7`, and two
parked Stories in `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4902-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4902-harness.txt"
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
  - id: 4-9
    unit: epic-4
    title: Park a waiting Story and pull the next
    kind: feature
    depends_on: []
    touches: ["src/park/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-9
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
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
  - id: 4-7
    unit: epic-4
    title: Check the app like a user
    kind: feature
    depends_on: []
    touches: ["src/app/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-7
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Park a waiting Story\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-9-park.md"
printf -- '---\ntitle: Lab loops\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-8-loop.md"
BASE=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
python3 - "$FACTORY_HOME" "$BASE" <<'PY'
import json, pathlib, sys
home, base = pathlib.Path(sys.argv[1]), sys.argv[2]
for story, loop in (("4-7", 1), ("4-8", 2)):
    path = home / f"gate/state/.factory/runs/{story}/state.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"id": f"0199a6f0-0490-7000-8000-0000000004{story[-1]}0", "time": "2026-11-04T08:00:00.000Z",
         "agent": "delivery-manager", "kind": "run.state-changed",
         "request_id": f"delivery-manager:run:{story}:claimed:1", "story_id": story, "from": None,
         "to": "claimed", "lab_id": "lab-1", "sha": base, "lab_loop": 0, "review_cycle": 0},
        {"id": f"0199a6f0-0490-7000-8000-0000000004{story[-1]}1", "time": "2026-11-04T08:05:00.000Z",
         "agent": "delivery-manager", "kind": "run.state-changed",
         "request_id": f"delivery-manager:run:{story}:parked:1", "story_id": story, "from": "building",
         "to": "parked", "lab_loop": loop, "review_cycle": 0},
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
PY
grep -qx 'runs/4-8/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/4-8/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
grep -qx 'runs/4-7/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/4-7/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
grep -qx 'runs/4-9/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/4-9/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4902-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4902-session.txt"
```
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4902-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4902-harness.txt"` prints `1`)  
**And** `lab-1` holds two parked Stories (verify: the `parked` row carries no `lab_id`, so read it from the `claimed` row — `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"], [r["lab_id"] for r in rows if "lab_id" in r][-1])' "$FACTORY_HOME/gate/state/.factory/runs/4-7/state.jsonl"` prints `parked lab-1` and the same for `4-8`)  

**When** the DM claims Story `4-9` at the cap, then claims parked Story `4-8`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
python3 - > "$RUN_DIR/evidence/tc-4902-checks.txt" 2>&1 <<'PY'
import json, os, pathlib, subprocess

home = pathlib.Path(os.environ["FACTORY_HOME"])
evidence = pathlib.Path(os.environ["RUN_DIR"]) / "evidence"
BASE = "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"


def seed_parked(story, loop):
    state = home / f"gate/state/.factory/runs/{story}/state.jsonl"
    state.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"id": f"0199a6f0-0490-7000-8000-0000000004{story[-1]}0", "time": "2026-11-04T08:00:00.000Z",
         "agent": "delivery-manager", "kind": "run.state-changed", "request_id": f"uat:4902:{story}:claimed",
         "story_id": story, "from": None, "to": "claimed", "lab_id": "lab-1", "sha": BASE,
         "lab_loop": 0, "review_cycle": 0},
        {"id": f"0199a6f0-0490-7000-8000-0000000004{story[-1]}1", "time": "2026-11-04T08:05:00.000Z",
         "agent": "delivery-manager", "kind": "run.state-changed", "request_id": f"uat:4902:{story}:parked",
         "story_id": story, "from": "building", "to": "parked", "lab_loop": loop, "review_cycle": 0},
    ]
    state.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def claim(tag, story_id, request_id):
    params = {"request_id": request_id, "story_id": story_id, "to": "claimed", "lab_id": "lab-1"}
    done = subprocess.run(["celestia", "run", "set"], input=json.dumps(params),
                          capture_output=True, text=True)
    (evidence / f"tc-4902-{tag}.json").write_text(done.stdout, encoding="utf-8")
    return done.returncode, json.loads(done.stdout)


# 1. Two parked Stories: the third claim is refused and nothing is appended.
seed_parked("4-7", 1)
seed_parked("4-8", 2)
state = home / "gate/state/.factory/runs/4-9/state.jsonl"
code, answer = claim("at-cap", "4-9", "delivery-manager:run:4-9:claim")
rows = [json.loads(line) for line in state.read_text().splitlines()] if state.exists() else []
print("at-cap", code, answer["code"], "lab-1" in answer["message"],
      "2 parked Stories" in answer["message"], "resume" in answer["message"], len(rows), sep=" ")

# 2. One of the two parked Stories resumes: the cap does not count the Story being claimed.
code, answer = claim("resume", "4-8", "delivery-manager:run:4-8:resume")
state = home / "gate/state/.factory/runs/4-8/state.jsonl"
rows = [json.loads(line) for line in state.read_text().splitlines()]
print("resume", code, rows[-1]["from"], rows[-1]["to"], rows[-1]["lab_loop"], sep=" ")
PY
cat "$RUN_DIR/evidence/tc-4902-checks.txt"
```
**Then** the third claim is refused `CF413`, names `lab-1`, the count and the resume, and appends nothing — verify: `grep -c '^at-cap 3 CF413 True True True 0$' "$RUN_DIR/evidence/tc-4902-checks.txt"` prints `1`  
**And** the parked Story's resume is allowed and keeps its `lab_loop` — verify: `grep -c '^resume 0 parked claimed 2$' "$RUN_DIR/evidence/tc-4902-checks.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
