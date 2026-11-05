#!/bin/bash
# TC-6.1-02, blocks in case order. Runs on the guest with RUN_DIR and PROJECT_ROOT exported.
set -u
export PROJECT_ROOT="${PROJECT_ROOT:-/Users/admin/celestia-factory}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR}"
mkdir -p "$RUN_DIR/evidence"

echo "== PRECONDITION =="
test ! -e /tmp/cfuat-37; echo "no_scratch_home_exit=$?"
mkdir -p "$RUN_DIR/evidence"

echo "== GIVEN =="
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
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

echo "== THEN deployed =="
echo "deployed_exit_count=$(grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6102-harness.txt")"

echo "== WHEN =="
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

echo "== VERIFY =="
ISSUE="$RUN_DIR/evidence/tc-6102-issue.json"
BODY="$RUN_DIR/evidence/tc-6102-body.txt"
echo "v_issue_status=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$ISSUE")"
echo "v_signature=$(grep -c '^signature True$' "$BODY")"
echo "v_signature_once=$(grep -c '^signature_once True$' "$BODY")"
echo "v_opening_heading_false=$(grep -c '^opening_heading False$' "$BODY")"
echo "v_opening_sentence_true=$(grep -c '^opening_sentence True$' "$BODY")"
echo "v_opening_sha_true=$(grep -c '^opening_sha True$' "$BODY")"
echo "v_headings=$(grep -c '^headings ## What was built|## How to try it on staging|## What to check$' "$BODY")"
echo "v_run_states_none=$(grep -c '^run_states none$' "$BODY")"
echo "v_lab_names_false=$(grep -c '^lab_names False$' "$BODY")"
echo "v_record_ids_false=$(grep -c '^record_ids False$' "$BODY")"
echo "v_celestia_calls_false=$(grep -c '^celestia_calls False$' "$BODY")"
echo "v_skill_shape=$(grep -c '^skill_shape True$' "$BODY")"
echo "v_skill_forbids=$(grep -c '^skill_forbids True$' "$BODY")"
echo "v_skill_sha=$(grep -c '^skill_sha True$' "$BODY")"
echo "v_skill_sm9=$(grep -c '^skill_sm9 True$' "$BODY")"
echo "short=$(cat "$RUN_DIR/evidence/tc-6102-short.txt")"

echo "== EXTRA OBSERVATION (gh state, not a case check) =="
cp "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6102-gh-state.json"
python3 - "$RUN_DIR/evidence/tc-6102-gh-state.json" <<'PY'
import json, sys
state = json.loads(open(sys.argv[1], encoding="utf-8").read())
issues = state.get("issues", [])
print("issue_count=", len(issues))
for issue in issues:
    print("issue", issue.get("number"), "|", issue.get("title"))
    print("  labels=", issue.get("labels"))
    print("  assignees=", issue.get("assignees") or issue.get("assignee"))
    print("  body_lines=", len(issue.get("body", "").splitlines()))
PY

echo "== CLEANUP =="
rm -rf /tmp/cfuat-37/scratch-6102
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "cleanup_exit=$?"
test ! -e /tmp/cfuat-37; echo "scratch_home_gone_exit=$?"
