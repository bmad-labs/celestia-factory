# TC-6.1-02: The Release report is plain, complete and free of Factory detail

Proves Story 6.1 acceptance criterion 1's second half and criterion 2 (`epics.md:1697-1700`, FR-13,
SM-1, SM-9) at the level the harness can reach: the body shape the DM skill asks for, the forbidden
detail, and the skill's own rule. The DM's prose is a model turn this case does not run, so the live
report stays the User's review.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds a
plan whose one unit `epic-6` is done; the stand-in `gh` holds the issue the case opens with the body the
skill documents.

**Harness gate**: Control PARTIAL — the real `celestia issue open` CLI, the real runner's notice and the
skill file on the VM, but no live DM turn: the case types the body the skill asks for. Observation YES —
the issue body in the stand-in `gh` state and the skill text read back, never the product's own report.
Verdict: runnable on `factory-lab`; the prose itself stays the User's review.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.1-02: the body has the opening and the three sections, and no internal detail

**Priority**: Critical
**Design Ref**: `skills/factory-delivery-manager/SKILL.md` "Release report";
`03-ingress-api/rpc/agent.issue.open.md` "Release report"; `prd.md` SM-1 and SM-9; FR-13

**Given** a harness home, a `staging` plan whose unit `epic-6` is done, and the DM session registered  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6102-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-6102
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
git --git-dir "$UAT_ORIGIN" rev-parse --short=7 staging > "$RUN_DIR/evidence/tc-6102-short.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6102-session.txt" 2>&1
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6102-harness.txt"` prints `1`)  

**When** the DM follows the skill's `## Release report` section and opens the issue  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
for _ in $(seq 1 25); do
  test -s "$FACTORY/agents/delivery-manager/inbox.jsonl" && break
  sleep 5
done
SHORT=$(cat "$RUN_DIR/evidence/tc-6102-short.txt")
python3 - "$RUN_DIR/evidence/tc-6102-open.json" "$SHORT" <<'PY'
import json, pathlib, sys
payload = {
    "request_id": f"delivery-manager:release:epic-6:{sys.argv[2]}",
    "title": "The login screen is ready to try",
    "body": (
        f"The login screen now works on staging at `{sys.argv[2]}`.\n\n"
        "## What was built\n\nA login form that checks the password and starts a session.\n\n"
        "## How to try it on staging\n\nRun `npm run dev` on `staging`, then open `/login` with the "
        "demo account.\n\n"
        "## What to check\n\n- A correct password opens the home page.\n"
        "- A wrong password shows an error under the field.\n"
    ),
    "labels": ["factory:release"],
    "assign_user": True,
}
pathlib.Path(sys.argv[1]).write_text(json.dumps(payload), encoding="utf-8")
PY
celestia issue open < "$RUN_DIR/evidence/tc-6102-open.json" > "$RUN_DIR/evidence/tc-6102-issue.json" 2>&1
cp "$PROJECT_ROOT/skills/factory-delivery-manager/SKILL.md" "$RUN_DIR/evidence/tc-6102-skill.md"
python3 - "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6102-skill.md" "$SHORT" > "$RUN_DIR/evidence/tc-6102-body.txt" 2>&1 <<'PY'
import json, sys
state = json.loads(open(sys.argv[1], encoding="utf-8").read())
skill = open(sys.argv[2], encoding="utf-8").read()
short = sys.argv[3]
body = state["issues"][0]["body"]
rows = body.splitlines()
# Every Agent body opens with its one-line signature, `**[Name · Role]**`, then a blank line; the
# report's own opening sentence is the first non-empty line after it.
signature = rows[0].strip() if rows else ""
own = [line for line in rows[1:] if line.strip()]
opening = own[0] if own else ""
lines = [line for line in rows if line.strip()]
headings = [line for line in lines if line.startswith("## ")]
run_states = ("claimed", "building", "validating", "reviewing", "grading", "merging", "parked")
internal = [word for word in run_states if word in body.lower()]
print("signature", signature.startswith("**[") and signature.endswith("]**"))
print("signature_once", bool(rows) and body.count(signature) == 1)
print("opening_heading", opening.startswith("#"))
print("opening_sentence", opening.endswith("."))
print("opening_sha", short in opening)
print("headings", "|".join(headings))
print("run_states", ",".join(internal) or "none")
print("lab_names", "lab-" in body.lower())
print("record_ids", "0199" in body)
print("celestia_calls", "celestia " in body)
section = skill.split("## Release report", 1)[1].split("## Park a waiting Story", 1)[0]
print("skill_shape", all(heading in section for heading in (
    "## What was built", "## How to try it on staging", "## What to check")))
print("skill_forbids", "Never write a run state, a Lab name, a record id" in section)
print("skill_sha", "at the short SHA from the item's summary" in section)
print("skill_sm9", "planned User work (SM-9)" in section and "not an interruption (SM-1)" in section and "never an" in section)
PY
cat "$RUN_DIR/evidence/tc-6102-issue.json" "$RUN_DIR/evidence/tc-6102-body.txt"
```  
**Then** the issue opens (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6102-issue.json"` prints `ok`)  
**And** the body starts with one Agent signature line, `**[…]**`, and no other (verify: `grep -c '^signature True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1` and `grep -c '^signature_once True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** its first own line after the signature is a plain sentence, not a heading (verify: `grep -c '^opening_heading False$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1` and `grep -c '^opening_sentence True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** that sentence names the tip's short SHA (verify: `grep -c '^opening_sha True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the three sections follow in order (verify: `grep -c '^headings ## What was built|## How to try it on staging|## What to check$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the body holds no run state word (verify: `grep -c '^run_states none$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the body holds no Lab name (verify: `grep -c '^lab_names False$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the body holds no record id (verify: `grep -c '^record_ids False$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the body holds no `celestia` command (verify: `grep -c '^celestia_calls False$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the skill asks for the same three sections (verify: `grep -c '^skill_shape True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the skill forbids run states, Lab names and record ids (verify: `grep -c '^skill_forbids True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the skill tells the DM to name the tip's short SHA (verify: `grep -c '^skill_sha True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  
**And** the skill says the report is planned User work, never an Escalation (verify: `grep -c '^skill_sm9 True$' "$RUN_DIR/evidence/tc-6102-body.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6102
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
