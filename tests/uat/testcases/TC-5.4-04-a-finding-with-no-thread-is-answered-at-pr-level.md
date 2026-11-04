# TC-5.4-04: A finding with no thread is answered at PR level

Proves Story 5.4's no-id decision (`epics.md:1548-1549`, AD-21, FR-10): when the review answers no id for
one finding's inline comment, the runner still writes the verdict file, that finding carries no
`comment_id` while its neighbour does, and the DM answers that finding at PR level with no `in_reply_to`,
naming its number and its `path:line`.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds an already-posted review whose second inline comment has no `id`, so the
runner adopts it and writes the file. No real GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.4-04: one PR-level comment naming the finding and its `path:line`

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.review.verdict.md`; `03-ingress-api/rpc/agent.comment.md`;
`02-factory-records/review.verdict.md` `findings[].comment_id`; `04-egress-api/github.md` "Comment on an
issue or PR"; `skills/factory-delivery-manager/SKILL.md` "Settle review comments"; AD-21; FR-10

**Given** a harness home with a review whose second inline comment answers no `id`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5404-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5404-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
python3 - "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, sys
path, sha = sys.argv[1], sys.argv[2]
state = json.load(open(path, encoding="utf-8"))
state["checks"] = {sha: [{"name": "factory-quality", "status": "completed", "conclusion": "success",
                          "app": {"slug": "celestia-factory"}}]}
state["reviews"] = [{
    "id": 1000,
    "html_url": "https://github.com/acme/uat37/pull/42#pullrequestreview-1000",
    "body": "Send back: 2 findings.",
    "commit_id": sha,
    "event": "COMMENT",
    "user": {"login": "celestia-factory[bot]"},
    "comments": [
        {"id": 1001, "path": "src/auth/lock.py", "line": 18,
         "body": "1. [blocking] PRD FR-12 AC2: The lock never ends; the User decides the unlock rule."},
        {"path": "src/auth/lock.py", "line": 7,
         "body": "2. [should-fix] architecture §4.3: Keep the counter in the session store."},
    ],
}]
json.dump(state, open(path, "w", encoding="utf-8"), indent=2)
PY
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0544-7000-8000-000000000544", "time": "2026-11-04T09:00:00Z", "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "seed:4-2:claimed", "story_id": "4-2", "from": null, "to": "claimed", "lab_id": "lab-1", "sha": "$(git --git-dir "$UAT_ORIGIN" rev-parse staging)", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0544-7000-8000-000000000545", "time": "2026-11-04T09:01:00Z", "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "seed:4-2:building", "story_id": "4-2", "from": "claimed", "to": "building", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0544-7000-8000-000000000546", "time": "2026-11-04T09:02:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0544-7000-8000-000000000547", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5404-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5404-session.txt"
```  
**Then** the runner answered — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5404-harness.txt"` prints `1`  

**When** the Review Lead's verdict is adopted, then the DM answers the finding with no thread  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
celestia review verdict <<'JSON' > "$RUN_DIR/evidence/tc-5404-verdict.json" 2>&1
{"request_id": "review-lead:verdict:42:3f9a1c2b7d4e", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends; the User decides the unlock rule."}, {"path": "src/auth/lock.py", "line": 7, "severity": "should-fix", "cites": "architecture §4.3", "text": "Keep the counter in the session store."}]}
JSON
cat "$RUN_DIR/evidence/tc-5404-verdict.json"
cp "$FACTORY/reviews/42/$PR_SHA.json" "$RUN_DIR/evidence/tc-5404-file.json"
sh -c '
  . "$HARNESS/env.sh"
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
    > "$RUN_DIR/evidence/tc-5404-dm-session.txt" 2>&1
  celestia comment <<"JSON"
{"request_id": "delivery-manager:comment:42:finding-2", "target": "pr", "number": 42, "text": "Finding 2 (src/auth/lock.py:7) does not stand: the counter is in the session store already, as the diff shows. Withdrawn?"}
JSON
' > "$RUN_DIR/evidence/tc-5404-reply.json" 2>&1
cat "$RUN_DIR/evidence/tc-5404-reply.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5404-gh-calls.jsonl"
python3 - "$RUN_DIR/evidence/tc-5404-file.json" "$RUN_DIR/evidence/tc-5404-reply.json" \
  "$RUN_DIR/evidence/tc-5404-gh-calls.jsonl" > "$RUN_DIR/evidence/tc-5404-facts.txt" <<'PY'
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
answer = json.load(open(sys.argv[2], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[3], encoding="utf-8")]
issue = [row for row in rows if row["argv"][:3] == ["issue", "comment", "42"]]
replies = [row for row in rows if "/replies" in row["argv"][1]]
body = issue[0]["stdin"] if issue else ""
first, second = document["findings"]
print("answer", answer["status"], answer["code"])
print("first id", first.get("comment_id"))
print("second id", second.get("comment_id", "absent"))
print("issue comments", len(issue))
print("replies", len(replies))
print("names number", "Finding 2" in body)
print("names anchor", "src/auth/lock.py:7" in body)
PY
cat "$RUN_DIR/evidence/tc-5404-facts.txt"
```  
**Then** the verdict call answered `ok` and the file holds one finding with an id and one without — verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5404-verdict.json"` prints `1`, `grep -c '^first id 1001$' "$RUN_DIR/evidence/tc-5404-facts.txt"` prints `1` and `grep -c '^second id absent$' "$RUN_DIR/evidence/tc-5404-facts.txt"` prints `1`  
**And** the DM's answer is `ok` and posts exactly one PR-level comment — verify: `grep -c '^answer ok CF000$' "$RUN_DIR/evidence/tc-5404-facts.txt"` prints `1` and `grep -c '^issue comments 1$' "$RUN_DIR/evidence/tc-5404-facts.txt"` prints `1`  
**And** the call opened no thread reply — verify: `grep -c '^replies 0$' "$RUN_DIR/evidence/tc-5404-facts.txt"` prints `1`  
**And** the comment names the finding's number and its `path:line` — verify: `grep -c '^names number True$' "$RUN_DIR/evidence/tc-5404-facts.txt"` prints `1` and `grep -c '^names anchor True$' "$RUN_DIR/evidence/tc-5404-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
