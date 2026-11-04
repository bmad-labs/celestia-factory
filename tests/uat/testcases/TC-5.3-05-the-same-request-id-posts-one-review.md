# TC-5.3-05: The same `request_id` posts one review

Proves Story 5.3's third acceptance block (`epics.md:1530-1531`, AD-16, D5): given a first call that posted
its review and wrote its file, the same JSON runs again and GitHub receives one review `POST` in total and no
second comment. Both answers are `ok` with the same `review_url`, never `CF104`.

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

### TC-5.3-05: one review `POST`, one file, two `ok` answers

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md:31` and the Idempotency row; `shared/domain/rules/github_writes.py`
`outside_action_key`; `02-factory-records/review.verdict.md` "written once"; D5, AD-16, AD-21

**Given** a harness home with green checks, one passing Scenario, and the Story at `validating` on the SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5305-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5305-harness.txt"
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
{"id": "0199a6f0-0530-7000-8000-000000000570", "time": "2026-11-04T09:00:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000571", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5305-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5305-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5305-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5305-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5305-session.txt"` prints `1`  

**When** the Review Lead runs the same JSON twice  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
cat > "$RUN_DIR/evidence/tc-5305-input.json" <<'JSON'
{"request_id": "review-lead:verdict:42:retry", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 1 finding.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends."}]}
JSON
celestia review verdict < "$RUN_DIR/evidence/tc-5305-input.json" > "$RUN_DIR/evidence/tc-5305-first.json" 2>&1
cat "$RUN_DIR/evidence/tc-5305-first.json"
cp "$FACTORY/reviews/42/$PR_SHA.json" "$RUN_DIR/evidence/tc-5305-file.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5305-gh-first.jsonl"
celestia review verdict < "$RUN_DIR/evidence/tc-5305-input.json" > "$RUN_DIR/evidence/tc-5305-second.json" 2>&1
cat "$RUN_DIR/evidence/tc-5305-second.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5305-gh-calls.jsonl"
python3 - "$RUN_DIR/evidence/tc-5305-first.json" "$RUN_DIR/evidence/tc-5305-second.json" \
  "$RUN_DIR/evidence/tc-5305-gh-calls.jsonl" "$RUN_DIR/evidence/tc-5305-file.json" \
  "$RUN_DIR/evidence/tc-5305-gh-first.jsonl" > "$RUN_DIR/evidence/tc-5305-facts.txt" <<'PY'
import json, sys
first = json.load(open(sys.argv[1], encoding="utf-8"))
second = json.load(open(sys.argv[2], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[3], encoding="utf-8")]
document = json.load(open(sys.argv[4], encoding="utf-8"))
early = [json.loads(line) for line in open(sys.argv[5], encoding="utf-8")]
review_posts = [r for r in rows if r["argv"][:4] == ["api", "repos/acme/uat37/pulls/42/reviews", "--method", "POST"]]
review_gets = [r for r in rows if r["argv"][:2] == ["api", "repos/acme/uat37/pulls/42/reviews"] and "--paginate" in r["argv"]]
first_gets = [r for r in early if r["argv"][:2] == ["api", "repos/acme/uat37/pulls/42/reviews"] and "--paginate" in r["argv"]]
issue_comments = [r for r in rows if r["argv"][:3] == ["issue", "comment", "42"]]
print("first", first["status"], first["code"], first["data"]["review_url"])
print("second", second["status"], second["code"], second["data"]["review_url"])
print("same url", first["data"]["review_url"] == second["data"]["review_url"])
print("review posts", len(review_posts))
print("first lookups", len(first_gets))
print("review lookups", len(review_gets))
print("pr comments", len(issue_comments))
print("file url", document["review_url"])
PY
cat "$RUN_DIR/evidence/tc-5305-facts.txt"
```  
**Then** both answers are `ok` with the same `review_url` — verify: `grep -c '^first ok CF000 https://github.com/acme/uat37/pull/42#pullrequestreview-1000$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1`, `grep -c '^second ok CF000 https://github.com/acme/uat37/pull/42#pullrequestreview-1000$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1` and `grep -c '^same url True$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1`  
**And** GitHub received one review `POST` in total — verify: `grep -c '^review posts 1$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1`  
**And** the posting call looked the reviews up once, and the second call answered from the file without a lookup — verify: `grep -c '^first lookups 1$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1` and `grep -c '^review lookups 1$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1`  
**And** no second comment was posted — verify: `grep -c '^pr comments 0$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1`  
**And** the file still holds the first review — verify: `grep -c '^file url https://github.com/acme/uat37/pull/42#pullrequestreview-1000$' "$RUN_DIR/evidence/tc-5305-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
