# TC-6.2-03: The merged fix reports on the issue and leaves it open

Proves Story 6.2 acceptance criterion 3 (`epics.md:1724-1726`, FR-14): when the fix Story merges, the
Delivery Manager comments on the User's issue with what changed and how to check it, one comment for one
request id, and closes nothing. The Factory gives no Agent an `issue close` command, so a close cannot
reach GitHub.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in
`gh` holds issue 63 open and answers `issue view --json comments` and `issue comment`; it logs every
call.

**Harness gate**: Control YES — the case posts the report the DM's skill posts with the real
`celestia comment`, and tries the close the DM must not make. Observation YES — it reads the runner's
answer, the stand-in `gh` state and the call log. The trigger, a `request-outcome` item that answers
`merged`, needs a real DM turn: the harness runs no model turn, so the trigger is BLOCKED and the acts it
produces are what this case drives. Verdict: the acts run on `factory-lab`; the trigger needs the User's
own DM session.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.2-03: one comment on the User's issue, no close

**Priority**: Critical
**Design Ref**: `skills/factory-delivery-manager/SKILL.md` `## A problem the User filed`;
`03-ingress-api/rpc/agent.comment.md`; `03-ingress-api/README.md` "Commands per Role (D19)";
AD-16; FR-14

**Given** a harness home, the DM's session, and the User's issue 63 still open  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6203-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 - "$UAT_GH_STATE" <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
state["issues"] = [
    {"number": 63, "url": "https://github.com/acme/uat37/issues/63",
     "title": "The login page is blank", "createdAt": "2026-11-06T08:00:00Z",
     "author": {"login": "octocat"},
     "body": "The login page is blank after a wrong password."},
]
pathlib.Path(sys.argv[1]).write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6203-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6203-session.txt"
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6203-harness.txt"` prints `1`)  

**When** the DM reports the merged fix on the User's issue  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-6203-comment.json"
{"request_id": "delivery-manager:comment:issue-63:6-2:1", "target": "issue", "number": 63, "text": "The blank login page is fixed on staging. A wrong password now shows an error and the page stays. To check it, open /login on staging and try any wrong password."}
JSON
python3 - "$RUN_DIR/evidence/tc-6203-comment.json" "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6203-report.txt" 2>&1 <<'PY'
import json, pathlib, sys
answer = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
state = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
issue = state["issues"][0]
comments = state["comments"].get("63", [])
print("status", answer.get("status"))
print("comment_id", answer.get("data", {}).get("comment_id"))
print("comments", len(comments))
print("says_fixed", "is fixed on staging" in comments[0]["body"] if comments else False)
print("says_check", "open /login on staging" in comments[0]["body"] if comments else False)
print("open", "state" not in issue or issue["state"] != "CLOSED")
print("marker", "<!-- factory-agent=delivery-manager;" in comments[0]["body"] if comments else False)
PY
cat "$RUN_DIR/evidence/tc-6203-report.txt"
grep '"issue", "comment"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-6203-comment-call.jsonl"
cat "$RUN_DIR/evidence/tc-6203-comment-call.jsonl"
```  
**Then** the answer is `ok` with the comment id (verify: `grep -c '^status ok$' "$RUN_DIR/evidence/tc-6203-report.txt"` prints `1` and `grep -c '^comment_id [0-9]\\+$' "$RUN_DIR/evidence/tc-6203-report.txt"` prints `1`)  
**And** the issue holds exactly one comment (verify: `grep -c '^comments 1$' "$RUN_DIR/evidence/tc-6203-report.txt"` prints `1`)  
**And** the comment says what changed and how to check it (verify: `grep -c '^says_fixed True$' "$RUN_DIR/evidence/tc-6203-report.txt"` prints `1` and `grep -c '^says_check True$' "$RUN_DIR/evidence/tc-6203-report.txt"` prints `1`)  
**And** the comment carries the DM's marker (verify: `grep -c '^marker True$' "$RUN_DIR/evidence/tc-6203-report.txt"` prints `1`)  
**And** the issue stays open for the User (verify: `grep -c '^open True$' "$RUN_DIR/evidence/tc-6203-report.txt"` prints `1`)  
**And** the call is `issue comment 63 --body-file -` (verify: `grep -c '"issue", "comment", "63"' "$RUN_DIR/evidence/tc-6203-comment-call.jsonl"` prints `1`)  

**When** the same request id answers again  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-6203-comment-again.json"
{"request_id": "delivery-manager:comment:issue-63:6-2:1", "target": "issue", "number": 63, "text": "The blank login page is fixed on staging. A wrong password now shows an error and the page stays. To check it, open /login on staging and try any wrong password."}
JSON
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6203-count-again.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
print("comments", len(state["comments"].get("63", [])))
PY
cat "$RUN_DIR/evidence/tc-6203-comment-again.json" "$RUN_DIR/evidence/tc-6203-count-again.txt"
```  
**Then** the issue still holds one comment (verify: `grep -c '^comments 1$' "$RUN_DIR/evidence/tc-6203-count-again.txt"` prints `1`)  

**When** the DM tries to close the User's issue  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
{ grep -c '"issue", "close"' "$UAT_GH_LOG" || true; } > "$RUN_DIR/evidence/tc-6203-close-before.txt"
set +e
celestia issue close 63 > "$RUN_DIR/evidence/tc-6203-close.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-6203-close.json"
set -e
{ grep -c '"issue", "close"' "$UAT_GH_LOG" || true; } > "$RUN_DIR/evidence/tc-6203-close-after.txt"
cat "$RUN_DIR/evidence/tc-6203-close.json"
```  
**Then** the CLI refuses the close, because the Factory gives no Agent that command (verify: `tail -1 "$RUN_DIR/evidence/tc-6203-close.json"` prints `exit=2` and the first line names `invalid choice: 'issue'`)  
**And** no `issue close` call reached GitHub (verify: `diff "$RUN_DIR/evidence/tc-6203-close-before.txt" "$RUN_DIR/evidence/tc-6203-close-after.txt"` prints nothing)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
