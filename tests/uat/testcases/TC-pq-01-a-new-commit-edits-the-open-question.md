# TC-pq-01: A new commit edits the open question

Proves the spec's rows "New SHA, no answer" and "New SHA after an answer" (`spec-pr-questions-on-the-pr.md`, FR-17): a
Silver grade at a new SHA edits the question comment while the User has not answered, and posts a new comment after the
User wrote on the PR. No issue opens.

**Status**: PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`)

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its
scratch home `/tmp/cfuat-37/home`. `fake-gh.py` keeps the PR's comments, labels and assignees in `$UAT_GH_STATE`.
`always_review = ["src/auth/**"]` makes a change of `src/auth/login.py` Silver.

**Harness gate**: Control YES: the case calls the real `celestia request` against the real runner. Observation YES: the
result is read from the stand-in GitHub state and the record files, not from the command's answer.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-pq-01: one question comment while the User has not answered

**Priority**: Critical
**Design Ref**: `shared/domain/rules/github_writes.py` `ask_once`; `04-egress-api/github.md` "One question comment per place"; FR-17, FR-19, AD-16

**Given** a harness home and a Silver PR whose question has no answer  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-pq01-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" > "$RUN_DIR/evidence/tc-pq01-session.txt" 2>&1
grade() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$1" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$1"}
JSON
}
FIRST=$("$HARNESS/seed-silver.sh" auth 'LOCKED = True')
echo "$FIRST" > "$RUN_DIR/evidence/tc-pq01-first.txt"
grade "$FIRST" > "$RUN_DIR/evidence/tc-pq01-grade-1.json" 2>&1
```  
**When** the PR is graded at a second SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
grade() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$1" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$1"}
JSON
}
facts() {
  python3 - "$UAT_GH_STATE" "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
comments = state["comments"].get("51", [])
asked = [c for c in comments if "question=true" in c["body"]]
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
print("questions", len(asked), "ids", [c["id"] for c in asked])
print("newest-quotes", [line for line in asked[-1]["body"].splitlines() if line.startswith("+")])
print("newest-keys", asked[-1]["body"].count("key="))
print("issues", len(state["issues"]))
print("opened", sum(r["kind"] == "escalation.opened" for r in rows))
print("closed", [r["outcome"] for r in rows if r["kind"] == "escalation.closed"])
PY
}
SECOND=$("$HARNESS/seed-silver.sh" auth 'LOCKED = "after five tries"')
grade "$SECOND" > "$RUN_DIR/evidence/tc-pq01-grade-2.json" 2>&1
facts > "$RUN_DIR/evidence/tc-pq01-edited.txt"
echo "expect superseded by $(echo "$SECOND" | cut -c1-12)" >> "$RUN_DIR/evidence/tc-pq01-edited.txt"
cat "$RUN_DIR/evidence/tc-pq01-edited.txt"
```  
**Then** the PR holds one question comment, and it quotes the new line (verify: `grep -c '^questions 1 ' "$RUN_DIR/evidence/tc-pq01-edited.txt"` and `grep -c 'after five tries' "$RUN_DIR/evidence/tc-pq01-edited.txt"` each print `1`)  
**And** the marker keeps the keys of both requests (verify: `grep -c '^newest-keys 2$' "$RUN_DIR/evidence/tc-pq01-edited.txt"` prints `1`)  
**And** no issue opened (verify: `grep -c '^issues 0$' "$RUN_DIR/evidence/tc-pq01-edited.txt"` prints `1`)  
**And** the first record closed as superseded by the second SHA (verify: the `closed` line of `tc-pq01-edited.txt` holds the text of its `expect` line, and `grep -c '^opened 2$' "$RUN_DIR/evidence/tc-pq01-edited.txt"` prints `1`)  

**When** the User writes "2: change X" on the PR, and the PR is graded at a third SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
grade() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$1" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$1"}
JSON
}
facts() {
  python3 - "$UAT_GH_STATE" "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
comments = state["comments"].get("51", [])
asked = [c for c in comments if "question=true" in c["body"]]
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
print("questions", len(asked), "ids", [c["id"] for c in asked])
print("newest-quotes", [line for line in asked[-1]["body"].splitlines() if line.startswith("+")])
print("newest-keys", asked[-1]["body"].count("key="))
print("issues", len(state["issues"]))
print("opened", sum(r["kind"] == "escalation.opened" for r in rows))
print("closed", [r["outcome"] for r in rows if r["kind"] == "escalation.closed"])
PY
}
sleep 2
python3 - "$UAT_GH_STATE" <<'PY'
import json, sys
from datetime import UTC, datetime
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["comments"]["51"].append({
    "id": 9001, "url": "https://github.com/acme/uat37/pull/51#issuecomment-9001", "body": "2: change X",
    "author": {"login": "octocat"},
    "createdAt": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
})
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
THIRD=$("$HARNESS/seed-silver.sh" auth 'LOCKED = "after three tries"')
grade "$THIRD" > "$RUN_DIR/evidence/tc-pq01-grade-3.json" 2>&1
facts > "$RUN_DIR/evidence/tc-pq01-after-answer.txt"
cat "$RUN_DIR/evidence/tc-pq01-after-answer.txt"
```  
**Then** the PR holds two question comments, and the newest quotes the third line (verify: `grep -c '^questions 2 ' "$RUN_DIR/evidence/tc-pq01-after-answer.txt"` and `grep -c 'after three tries' "$RUN_DIR/evidence/tc-pq01-after-answer.txt"` each print `1`)  
**And** the runner closed no PR and no issue (verify: `grep -c '"issue", "close"' "$UAT_GH_LOG"` prints `0`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
