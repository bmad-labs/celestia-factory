# TC-6.2-02: The PO adds the User's issue as one `fix` Story by Plan PR

Proves Story 6.2 acceptance criterion 2 (`epics.md:1719-1722`, FR-14, AD-16): when the Delivery Manager
asks the PO for a fix Story linked to the issue, the PO adds one `kind: fix` Story at the front of the
current work unit, titled `fix: <issue title> (#<n>)`, and opens it as a Plan PR whose body names the
issue. The Story then enters the plan the normal Lab loop claims from.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The PO works in
`$FACTORY_HOME/work/po` on `plan/epic-3`; the stand-in `gh` answers `pr create` and logs every call.

**Harness gate**: Control YES for the PO leg — the case writes the Plan PR the PO's skill produces and
opens it with the real `celestia pr open` through the real runner. Observation YES — it reads the
runner's answer, the `gh` call log and the branch's plan. The DM's `SendMessage` ask is a Claude Code tool
call: the harness runs no model turn, so that leg is BLOCKED and the ask is exercised by
`test_delivery_manager_skill_user_issue.py` instead. Verdict: the PO leg runs on `factory-lab`; the ask
leg needs the User's own DM session.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.2-02: one `fix` Story at the front, named in the Plan PR body

**Priority**: Critical
**Design Ref**: `skills/factory-po/SKILL.md` `### Fix Stories first`;
`skills/factory-delivery-manager/SKILL.md` `## A problem the User filed`;
`03-ingress-api/rpc/agent.pr.open.md`; `01-project-structure/modules.md` `Plan PR`;
AD-16; FR-14

**Given** a harness home, and the PO's branch carrying the unit `epic-6` with the User's fix Story first  
```bash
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
    approved_by: 0199a6f0-0006-7000-8000-000000000001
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
# `celestia pr open` reads the pushed head, so the branch the PR opens at has to carry the fix Story.
git -C "$PO" push -q origin plan/epic-3
python3 "$HARNESS/write-session.py" po po Nahida \
  > "$RUN_DIR/evidence/tc-6202-session.txt" 2>&1
python3 - "$PO/$PLAN" > "$RUN_DIR/evidence/tc-6202-order.txt" 2>&1 <<'PY'
import sys
ids = [line.strip() for line in open(sys.argv[1], encoding="utf-8") if line.strip().startswith("- id: ")]
print("order", ",".join(value.split(": ", 1)[1] for value in ids))
PY
cat "$RUN_DIR/evidence/tc-6202-session.txt" "$RUN_DIR/evidence/tc-6202-order.txt"
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6202-harness.txt"` prints `1`)  
**And** the branch plan holds the fix Story before the planned Story (verify: `grep -c '^order epic-6,6-2,6-3$' "$RUN_DIR/evidence/tc-6202-order.txt"` prints `1`)  

**When** the PO opens the Plan PR for the current work unit  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-6202-plan-pr.json"
{"request_id": "po:pr:epic-6:fix-63", "kind": "plan", "branch": "plan/epic-3", "title": "The fix for issue 63", "summary": "The User filed a blank login page. The fix Story restores it, then the login Stories go on.", "body": "Fixes the problem the User filed in #63. The Story checks the password before it renders the page."}
JSON
python3 - "$RUN_DIR/evidence/tc-6202-plan-pr.json" > "$RUN_DIR/evidence/tc-6202-plan-pr.txt" 2>&1 <<'PY'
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
```  
**Then** the answer is `ok` with `base: staging` and one PR number (verify: `grep -c '^status ok$' "$RUN_DIR/evidence/tc-6202-plan-pr.txt"` prints `1`, `grep -c '^base staging$' "$RUN_DIR/evidence/tc-6202-plan-pr.txt"` prints `1`, and `grep -c '^pr [0-9]\\+$' "$RUN_DIR/evidence/tc-6202-plan-pr.txt"` prints `1`)  
**And** the call names the PO's branch and the `staging` base (verify: `grep -c '"--head", "plan/epic-3", "--base", "staging"' "$RUN_DIR/evidence/tc-6202-create-call.jsonl"` prints `1`)  
**And** the Plan PR body names issue 63 (verify: `grep -c '^names_issue True$' "$RUN_DIR/evidence/tc-6202-body.txt"` prints `1`)  
**And** the body writes no closing keyword (verify: `grep -c '^closes_keyword False$' "$RUN_DIR/evidence/tc-6202-body.txt"` prints `1`)  

**When** the plan on the branch is read as the loop reads it  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
python3 - "$FACTORY_HOME/work/po/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" \
  > "$RUN_DIR/evidence/tc-6202-story.txt" 2>&1 <<'PY'
import sys
rows = open(sys.argv[1], encoding="utf-8").read().splitlines()
start = next(index for index, row in enumerate(rows) if row.strip() == "stories:")
item, seen = [], False
for row in rows[start + 1 :]:
    if row and not row.startswith(" "):
        break
    if row.strip().startswith("- id:"):
        if seen:
            break
        seen = True
    if seen:
        item.append(row)
fields = {}
for row in item:
    text = row.strip()[2:] if row.strip().startswith("- ") else row.strip()
    key, _, value = text.partition(": ")
    if key and " " not in key:
        fields.setdefault(key, value.strip().strip("'\""))
print("first", fields.get("id", ""))
print("kind", fields.get("kind", ""))
print("title", fields.get("title", ""))
print("depends_on", fields.get("depends_on", ""))
print("unit", fields.get("unit", ""))
PY
cat "$RUN_DIR/evidence/tc-6202-story.txt"
```  
**Then** the first Story is the fix (verify: `grep -c '^first 6-2$' "$RUN_DIR/evidence/tc-6202-story.txt"` prints `1`)  
**And** its kind is `fix` (verify: `grep -c '^kind fix$' "$RUN_DIR/evidence/tc-6202-story.txt"` prints `1`)  
**And** its title is the issue title with the suffix the DM reads (verify: `grep -c '^title fix: The login page is blank (#63)$' "$RUN_DIR/evidence/tc-6202-story.txt"` prints `1`)  
**And** it has no dependency (verify: `grep -c '^depends_on \\[\\]$' "$RUN_DIR/evidence/tc-6202-story.txt"` prints `1`)  
**And** it stays in the current work unit (verify: `grep -c '^unit epic-6$' "$RUN_DIR/evidence/tc-6202-story.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
