# TC-5.3-03: A finding with no line becomes a PR comment

Proves Story 5.3 acceptance criterion 3 (`epics.md:1524`, FR-9): given one finding with a line and one
without, the review carries one inline comment and the PR gets one issue comment whose body names the second
finding.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds the GitHub stand-in's check runs and the three moves before the verdict. No
real GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.3-03: one inline comment and one PR comment, one finding each

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md:62`; `shared/domain/rules/review_verdict.py` `comment_text`;
`02-factory-records/P_VERDICT.schema.json`; FR-9, AD-21

**Given** a harness home with green checks and one passing Scenario at the PR SHA, and the Story at
`validating` on that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5303-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5303-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
python3 - "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, sys
path, sha = sys.argv[1], sys.argv[2]
state = json.load(open(path, encoding="utf-8"))
state["checks"] = {sha: [
    {"name": "factory-quality", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
]}
json.dump(state, open(path, "w", encoding="utf-8"), indent=2)
PY
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000550", "time": "2026-11-04T09:00:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000551", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5303-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5303-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5303-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5303-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5303-session.txt"` prints `1`  

**When** the Review Lead sends back one lined finding and one finding about the PR as a whole  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
celestia review verdict <<'JSON' > "$RUN_DIR/evidence/tc-5303-verdict.json" 2>&1
{"request_id": "review-lead:verdict:42:noline", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends."}, {"severity": "suggestion", "cites": "Story 4-2 criterion 3", "text": "The PR title does not name the Story id."}]}
JSON
cat "$RUN_DIR/evidence/tc-5303-verdict.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5303-gh-calls.jsonl"
cp "$FACTORY/reviews/42/$PR_SHA.json" "$RUN_DIR/evidence/tc-5303-file.json"
python3 - "$RUN_DIR/evidence/tc-5303-verdict.json" "$RUN_DIR/evidence/tc-5303-gh-calls.jsonl" \
  "$RUN_DIR/evidence/tc-5303-file.json" > "$RUN_DIR/evidence/tc-5303-facts.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
review_posts = [r for r in rows if r["argv"][:4] == ["api", "repos/acme/uat37/pulls/42/reviews", "--method", "POST"]]
issue_comments = [r for r in rows if r["argv"][:3] == ["issue", "comment", "42"]]
document = json.load(open(sys.argv[3], encoding="utf-8"))
payload = json.loads(review_posts[0]["stdin"])
print("answer", answer["status"], answer["code"])
print("review posts", len(review_posts))
print("inline comments", len(payload["comments"]))
print("inline body", payload["comments"][0]["body"])
print("pr comments", len(issue_comments))
print("pr comment names", issue_comments[0]["stdin"].splitlines()[0])
print("pr comment says", [line for line in issue_comments[0]["stdin"].splitlines() if line.startswith("2. ")][0])
print("file findings", len(document["findings"]))
PY
cat "$RUN_DIR/evidence/tc-5303-facts.txt"
```  
**Then** the call posted one review with one inline comment — verify: `grep -c '^answer ok CF000$' "$RUN_DIR/evidence/tc-5303-facts.txt"` prints `1`, `grep -c '^review posts 1$' "$RUN_DIR/evidence/tc-5303-facts.txt"` prints `1` and `grep -c '^inline comments 1$' "$RUN_DIR/evidence/tc-5303-facts.txt"` prints `1`  
**And** the inline comment is the lined finding in the AC's format — verify: `grep -F -c 'inline body 1. [blocking] PRD FR-12 AC2: The lock never ends.' "$RUN_DIR/evidence/tc-5303-facts.txt"` prints `1`  
**And** the PR got exactly one issue comment — verify: `grep -c '^pr comments 1$' "$RUN_DIR/evidence/tc-5303-facts.txt"` prints `1`  
**And** that comment's body names the second finding — verify: `grep -c '^pr comment says 2. \[suggestion\] Story 4-2 criterion 3: The PR title does not name the Story id.$' "$RUN_DIR/evidence/tc-5303-facts.txt"` prints `1`  
**And** the file holds both findings — verify: `grep -c '^file findings 2$' "$RUN_DIR/evidence/tc-5303-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
