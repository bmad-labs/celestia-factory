# TC-5.3-01: A send-back posts one review with two inline comments

Proves Story 5.3 acceptance criterion 1 (`epics.md:1520-1526`, AD-21, FR-9): given green CI and a passing
Scenario at the PR SHA, the Review Lead's `celestia review verdict` with `send-back` and two findings posts
one GitHub review with event `COMMENT`, two inline comments in the AC's format and a body of the verdict and
the count, and writes `reviews/42/<sha>.json` with both findings numbered from 1.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds the GitHub stand-in's check runs for the SHA and the three moves before the
verdict, because they are the precondition, not the behaviour under test. No real GitHub, keychain, product
repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.3-01: one `COMMENT` review, two inline comments, one verdict file

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.review.verdict.md`; `02-factory-records/review.verdict.md`;
`04-egress-api/github.md` "Review with inline comments" and the field sources for `body` and `comments[]`;
`01-project-structure/modules.md` `SubmitVerdictUseCase`; `shared/domain/rules/review_verdict.py`; D5, AD-21

**Given** a harness home with green checks and one passing Scenario at the PR SHA, and the Story at
`validating` on that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5301-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5301-harness.txt"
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
    {"name": "factory-quality/tests", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
]}
json.dump(state, open(path, "w", encoding="utf-8"), indent=2)
PY
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000530", "time": "2026-11-04T09:00:00Z", "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "seed:4-2:claimed", "story_id": "4-2", "from": null, "to": "claimed", "lab_id": "lab-1", "sha": "$(git --git-dir "$UAT_ORIGIN" rev-parse staging)", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0530-7000-8000-000000000531", "time": "2026-11-04T09:01:00Z", "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "seed:4-2:building", "story_id": "4-2", "from": "claimed", "to": "building", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0530-7000-8000-000000000532", "time": "2026-11-04T09:02:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000533", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5301-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5301-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5301-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5301-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5301-session.txt"` prints `1`  

**When** the Review Lead sends back two findings on that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
celestia review verdict <<'JSON' > "$RUN_DIR/evidence/tc-5301-verdict.json" 2>&1
{"request_id": "review-lead:verdict:42:3f9a1c2b7d4e", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends; the User decides the unlock rule."}, {"path": "src/auth/lock.py", "line": 7, "severity": "should-fix", "cites": "architecture §4.3", "text": "Keep the counter in the session store."}]}
JSON
cat "$RUN_DIR/evidence/tc-5301-verdict.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5301-gh-calls.jsonl"
cp "$FACTORY/reviews/42/$PR_SHA.json" "$RUN_DIR/evidence/tc-5301-file.json"
python3 - "$RUN_DIR/evidence/tc-5301-verdict.json" "$RUN_DIR/evidence/tc-5301-gh-calls.jsonl" \
  "$RUN_DIR/evidence/tc-5301-file.json" > "$RUN_DIR/evidence/tc-5301-facts.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
review_posts = [r for r in rows if r["argv"][:4] == ["api", "repos/acme/uat37/pulls/42/reviews", "--method", "POST"]]
issue_comments = [r for r in rows if r["argv"][:3] == ["issue", "comment", "42"]]
document = json.load(open(sys.argv[3], encoding="utf-8"))
payload = json.loads(review_posts[0]["stdin"])
print("answer", answer["status"], answer["code"])
print("review posts", len(review_posts))
print("event", payload["event"])
print("body", payload["body"].splitlines()[0])
print("comments", len(payload["comments"]))
for comment in payload["comments"]:
    print(comment["path"], comment["line"], comment["side"], comment["body"])
print("pr comments", len(issue_comments))
print("file", document["verdict"], document["review_url"])
for finding in document["findings"]:
    print("finding", finding["n"], finding["path"], finding["line"])
print("verdict path", answer["data"]["verdict_path"])
PY
cat "$RUN_DIR/evidence/tc-5301-facts.txt"
```  
**Then** the answer is `ok` with `CF000` and both fields — verify: `grep -c '^answer ok CF000$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1` and `grep -c '^verdict path reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`  
**And** one review was posted, with event `COMMENT` and the verdict line as its body — verify: `grep -c '^review posts 1$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`, `grep -c '^event COMMENT$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1` and `grep -c '^body Send back: 2 findings.$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`  
**And** the review carries two inline comments on their lines in the AC's format — verify: `grep -c '^comments 2$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`, `grep -F -c 'src/auth/lock.py 18 RIGHT 1. [blocking] PRD FR-12 AC2: The lock never ends; the User decides the unlock rule.' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1` and `grep -F -c 'src/auth/lock.py 7 RIGHT 2. [should-fix] architecture §4.3: Keep the counter in the session store.' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`  
**And** the call posted no PR comment — verify: `grep -c '^pr comments 0$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`  
**And** the verdict file holds the verdict, the review URL and both findings numbered from 1 — verify: `grep -c '^file send-back https://github.com/acme/uat37/pull/42#pullrequestreview-1000$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`, `grep -c '^finding 1 src/auth/lock.py 18$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1` and `grep -c '^finding 2 src/auth/lock.py 7$' "$RUN_DIR/evidence/tc-5301-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
