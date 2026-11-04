# TC-5.3-04: A refused review moves to PR comments

Proves Story 5.3's second acceptance block (`epics.md:1527-1528`, `github.md:85`): given the GitHub stand-in
answers `HTTP 422` to the first review `POST`, the call retries once with no inline comment and then posts
one PR comment per lined finding.

The demotion moves every inline comment of that review, not only the refused one, because GitHub's answer
names no comment index. This case has two lined findings, so both move. It then deletes the verdict file
and calls again with another `request_id`, which walks the demoted-adoption path: the review is adopted,
the two marker comments are found and not posted again, and the file is rebuilt.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds the GitHub stand-in's check runs, the three moves before the verdict, and one
scripted `failures` entry that answers the first review `POST` with `HTTP 422`. No real GitHub, keychain,
product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.3-04: two review `POST`s, the second without comments, then two PR comments

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md:85` (the `HTTP 422` answer) and `:62`; `shared/domain/apis/github_api.py`
`ReviewLineRefused`; `shared/api/impl/github_gh_api.py` `create_review`; `SubmitVerdictUseCase._demoted`;
FR-9, AD-16

**Given** a harness home with green checks, one passing Scenario, and a stand-in that answers the first
review `POST` with `HTTP 422`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5304-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5304-harness.txt"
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
state["failures"] = [
    {
        "match": ["api", "repos/acme/uat37/pulls/42/reviews", "--method", "POST", "--input", "-"],
        "status": 1,
        "message": "HTTP 422: Validation Failed",
    }
]
json.dump(state, open(path, "w", encoding="utf-8"), indent=2)
PY
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000560", "time": "2026-11-04T09:00:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000561", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5304-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5304-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5304-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5304-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5304-session.txt"` prints `1`  

**When** the Review Lead sends back two lined findings, and the first review is refused  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
celestia review verdict <<'JSON' > "$RUN_DIR/evidence/tc-5304-verdict.json" 2>&1
{"request_id": "review-lead:verdict:42:demote", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends."}, {"path": "src/auth/lock.py", "line": 7, "severity": "should-fix", "cites": "architecture §4.3", "text": "Keep the counter in the session store."}]}
JSON
cat "$RUN_DIR/evidence/tc-5304-verdict.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5304-gh-calls.jsonl"
cp "$RUN_DIR/evidence/tc-5304-gh-calls.jsonl" "$RUN_DIR/evidence/tc-5304-gh-first.jsonl"
rm -f "$FACTORY/reviews/42/$PR_SHA.json"
celestia review verdict <<'JSON' > "$RUN_DIR/evidence/tc-5304-second.json" 2>&1
{"request_id": "review-lead:verdict:42:demote:again", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends."}, {"path": "src/auth/lock.py", "line": 7, "severity": "should-fix", "cites": "architecture §4.3", "text": "Keep the counter in the session store."}]}
JSON
cat "$RUN_DIR/evidence/tc-5304-second.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5304-gh-calls.jsonl"
python3 - "$RUN_DIR/evidence/tc-5304-verdict.json" "$RUN_DIR/evidence/tc-5304-gh-calls.jsonl" \
  "$FACTORY/reviews/42/$PR_SHA.json" "$RUN_DIR/evidence/tc-5304-second.json" \
  > "$RUN_DIR/evidence/tc-5304-facts.txt" <<'PY'
import json, os, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
second_answer = json.load(open(sys.argv[4], encoding="utf-8"))
review_posts = [r for r in rows if r["argv"][:4] == ["api", "repos/acme/uat37/pulls/42/reviews", "--method", "POST"]]
issue_comments = [r for r in rows if r["argv"][:3] == ["issue", "comment", "42"]]
first = json.loads(review_posts[0]["stdin"]) if review_posts else {}
second = json.loads(review_posts[1]["stdin"]) if len(review_posts) > 1 else {}
document = json.load(open(sys.argv[3], encoding="utf-8"))
print("answer", answer["status"], answer["code"])
print("second", second_answer["status"], second_answer["code"])
print("review posts", len(review_posts))
print("first comments", len(first.get("comments", [])))
print("retry comments", len(second.get("comments", [])))
print("retry event", second.get("event"))
print("pr comments", len(issue_comments))
for row in issue_comments:
    lines = row["stdin"].splitlines()
    print("pr comment", [line for line in lines if line[:2] in ("1.", "2.")][0])
    print("pr anchor", [line for line in lines if line.startswith("src/")][0])
    print("pr marker", [line for line in lines if line.startswith("<!-- factory-agent=")][0])
print("file exists", os.path.exists(sys.argv[3]))
print("file request", document["request_id"])
PY
cat "$RUN_DIR/evidence/tc-5304-facts.txt"
```  
**Then** the call answered `ok` — verify: `grep -c '^answer ok CF000$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  
**And** GitHub received exactly two review `POST`s, and the adoption after the file was deleted added none — verify: `grep -c '^review posts 2$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  
**And** the first held both inline comments and the retry held none — verify: `grep -c '^first comments 2$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1` and `grep -c '^retry comments 0$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  
**And** the retry is still a `COMMENT` review — verify: `grep -c '^retry event COMMENT$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  
**And** each demoted finding reached one PR comment, with its own `path:line` — verify: `grep -c '^pr comments 2$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`, `grep -F -c 'pr comment 1. [blocking] PRD FR-12 AC2: The lock never ends.' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`, `grep -F -c 'pr comment 2. [should-fix] architecture §4.3: Keep the counter in the session store.' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`, `grep -c '^pr anchor src/auth/lock.py:18$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1` and `grep -c '^pr anchor src/auth/lock.py:7$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  
**And** each PR comment carries its own stable marker — verify: `grep -c '^pr marker <!-- factory-agent=review-lead; key=review.verdict:4-2:42-3f9a1c2b7d4e#1 -->$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1` and `grep -c '^pr marker <!-- factory-agent=review-lead; key=review.verdict:4-2:42-3f9a1c2b7d4e#2 -->$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  
**And** the second call adopted the review, posted no comment, and answered `ok` — verify: `grep -c '^second ok CF000$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  
**And** the verdict file was rebuilt under the second `request_id`, because the review the lookup finds is the retry — verify: `grep -c '^file exists True$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1` and `grep -c '^file request review-lead:verdict:42:demote:again$' "$RUN_DIR/evidence/tc-5304-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
