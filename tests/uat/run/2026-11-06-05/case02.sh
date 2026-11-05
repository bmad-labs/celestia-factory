#!/bin/bash
set -uo pipefail
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6206/tc-6202
mkdir -p "$RUN_DIR/evidence"
cd "$PROJECT_ROOT"

# ---------------- Given (case block, verbatim) ----------------
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6202-harness.txt" 2>&1
. "$HARNESS/env.sh"
PO="$FACTORY_HOME/work/po"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
cat > "$PO/$PLAN" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The login Stories share one design.
    approved_by: decision:epic-6:2026-11-05
stories:
  - id: 6-2
    unit: epic-6
    title: "fix: The login page is blank (#63)"
    kind: fix
    depends_on: []
    touches:
      - src/auth/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-14
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  - id: 6-3
    unit: epic-6
    title: Remember the last login name
    kind: feature
    depends_on: []
    touches:
      - src/auth/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-14
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
YAML
git -C "$PO" add --all
git -C "$PO" -c user.name=UAT -c user.email=uat@example.com commit -q -m "6-2: the User's fix Story"
python3 "$HARNESS/write-session.py" po po Nahida \
  > "$RUN_DIR/evidence/tc-6202-session.txt" 2>&1
python3 - "$PO/$PLAN" > "$RUN_DIR/evidence/tc-6202-order.txt" 2>&1 <<'PY'
import sys
ids = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip().startswith("- id: ")]
print("order", ",".join(value.split(": ", 1)[1] for value in ids))
PY
cat "$RUN_DIR/evidence/tc-6202-session.txt" "$RUN_DIR/evidence/tc-6202-order.txt"

E="$RUN_DIR/evidence"
echo "CHECK g_regex_deployed_exit_0 $(grep -c 'deployed_exit=0' "$E/tc-6202-harness.txt")"
echo "CHECK order_fix_first $(grep -c '^order epic-6,6-2,6-3$' "$E/tc-6202-order.txt")"

# ---------------- When 1 (case block, verbatim) ----------------
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-6202-plan-pr.json"
{"request_id": "po:pr:epic-6:fix-63", "kind": "plan", "branch": "plan/epic-3", "title": "The fix for issue 63", "summary": "The User filed a blank login page. The fix Story restores it, then the login Stories go on.", "body": "Fixes the problem the User filed in #63. The Story checks the password before it renders the page."}
JSON
python3 - "$RUN_DIR/evidence/tc-6202-plan-pr.json" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
print("status", answer.get("status"))
print("base", answer.get("data", {}).get("base"))
print("pr", answer.get("data", {}).get("pr"))
PY
grep '"pr", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-6202-create-call.jsonl"
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6202-body.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
pr = state["prs"][-1]
print("head", pr["head"])
print("base", pr["base"])
print("names_issue", "#63" in pr["body"])
print("closes_keyword", "Closes #63" in pr["body"] or "closes #63" in pr["body"])
PY
cat "$RUN_DIR/evidence/tc-6202-body.txt"

echo "CHECK answer_status_ok $(grep -c '^status ok$' "$E/tc-6202-plan-pr.json")"
echo "CHECK answer_base_staging $(grep -c '^base staging$' "$E/tc-6202-plan-pr.json")"
echo "CHECK answer_pr_number $(grep -c '^pr [0-9]\+$' "$E/tc-6202-plan-pr.json")"
echo "CHECK call_head_base $(grep -c '"--head", "plan/epic-3", "--base", "staging"' "$E/tc-6202-create-call.jsonl")"
echo "CHECK body_names_issue $(grep -c '^names_issue True$' "$E/tc-6202-body.txt")"
echo "CHECK body_no_closing_keyword $(grep -c '^closes_keyword False$' "$E/tc-6202-body.txt")"

# ---------------- When 2 (case block, verbatim) ----------------
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
python3 - "$FACTORY_HOME/work/po/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" \
  > "$RUN_DIR/evidence/tc-6202-story.txt" 2>&1 <<'PY'
import sys, yaml
plan = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))
stories = plan["stories"]
fix = stories[0]
print("first", fix["id"])
print("kind", fix["kind"])
print("title", fix["title"])
print("depends_on", fix["depends_on"])
print("unit", fix["unit"])
PY
cat "$RUN_DIR/evidence/tc-6202-story.txt"

echo "CHECK first_is_fix $(grep -c '^first 6-2$' "$E/tc-6202-story.txt")"
echo "CHECK kind_fix $(grep -c '^kind fix$' "$E/tc-6202-story.txt")"
echo "CHECK title_suffix $(grep -c '^title fix: The login page is blank (#63)$' "$E/tc-6202-story.txt")"
echo "CHECK no_dependency $(grep -c '^depends_on \[\]$' "$E/tc-6202-story.txt")"
echo "CHECK unit_epic_6 $(grep -c '^unit epic-6$' "$E/tc-6202-story.txt")"

SNAP="$RUN_DIR/evidence/state"; mkdir -p "$SNAP"
cp /tmp/cfuat-37/gh-state.json "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/gate/state/.factory/github-watch.json "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/gate/state/.factory/agents/delivery-manager/inbox.jsonl "$SNAP/" 2>/dev/null
cp /tmp/cfuat-37/home/work/po/.ai-aftifacts/implementation-artifacts/factory-plan.yaml "$SNAP/" 2>/dev/null

# ---------------- Cleanup (case block, verbatim) ----------------
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "CASE02_DONE"
