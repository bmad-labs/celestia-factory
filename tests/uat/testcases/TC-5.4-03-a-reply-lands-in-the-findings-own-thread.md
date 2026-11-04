# TC-5.4-03: A reply lands in the finding's own thread

Proves Story 5.4 acceptance criterion 2 (`epics.md:1548-1549`, `03-ingress-api/rpc/agent.comment.md`,
AD-21): a verdict file whose finding 1 holds `comment_id: 1001`, and the DM's `celestia comment` with
`in_reply_to: 1001`, make one `POST repos/.../pulls/42/comments/1001/replies` call and answer the new
comment id.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-06/`), 8/8 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The verdict file is seeded, and the stand-in `gh` answers the reply. No real GitHub,
keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.4-03: one reply on the finding's `comment_id`

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.comment.md` "Thread reply"; `04-egress-api/github.md`
"Reply in a review thread"; `02-factory-records/review.verdict.md` `findings[].comment_id`; AD-21; FR-10

**Given** a harness home with a verdict file whose finding 1 holds `comment_id: 1001`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5403-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5403-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
mkdir -p "$FACTORY/reviews/42"
cat > "$FACTORY/reviews/42/$PR_SHA.json" <<'JSON'
{
  "id": "0199a6f0-0543-7000-8000-000000000543",
  "time": "2026-11-04T09:00:00.000Z",
  "agent": "review-lead",
  "kind": "review.verdict",
  "request_id": "review-lead:verdict:42:3f9a1c2b7d4e",
  "story_id": "4-2",
  "pr": 42,
  "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
  "verdict": "send-back",
  "review_url": "https://github.com/acme/uat37/pull/42#pullrequestreview-1000",
  "findings": [
    {"n": 1, "path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": "PRD FR-12 AC2", "text": "The lock never ends.", "comment_id": 1001}
  ]
}
JSON
```  
**Then** the runner answered — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5403-harness.txt"` prints `1`  

**When** the DM replies on that finding's thread  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
sh -c '
  . "$HARNESS/env.sh"
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
    > "$RUN_DIR/evidence/tc-5403-dm-session.txt" 2>&1
  celestia comment <<"JSON"
{"request_id": "delivery-manager:comment:42:1001", "target": "pr", "number": 42, "text": "Finding 1 cites FR-12 AC2, which the Story does not cover. Does the lock rule belong in a new Story?", "in_reply_to": 1001}
JSON
' > "$RUN_DIR/evidence/tc-5403-reply.json" 2>&1
cat "$RUN_DIR/evidence/tc-5403-reply.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5403-gh-calls.jsonl"
python3 - "$RUN_DIR/evidence/tc-5403-reply.json" "$RUN_DIR/evidence/tc-5403-gh-calls.jsonl" \
  > "$RUN_DIR/evidence/tc-5403-facts.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
replies = [row for row in rows if row["argv"][:2] == ["api", "repos/acme/uat37/pulls/42/comments/1001/replies"]]
issue = [row for row in rows if row["argv"][:2] == ["issue", "comment"]]
print("answer", answer["status"], answer["code"])
print("replies", len(replies))
print("method", replies[0]["argv"][3] if replies else "none")
body = json.loads(replies[0]["stdin"])["body"] if replies else ""
head, _, rest = body.partition("\n\n")
print("body head", head)
print("body next", rest.startswith("Finding 1 cites FR-12 AC2"))
print("issue comments", len(issue))
print("comment id", answer["data"]["comment_id"])
PY
cat "$RUN_DIR/evidence/tc-5403-facts.txt"
```  
**Then** the answer is `ok` with `CF000` and the new comment id — verify: `grep -c '^answer ok CF000$' "$RUN_DIR/evidence/tc-5403-facts.txt"` prints `1` and `grep -c '^comment id 3001$' "$RUN_DIR/evidence/tc-5403-facts.txt"` prints `1`  
**And** exactly one reply was posted on comment 1001 in thread 42 — verify: `grep -c '^replies 1$' "$RUN_DIR/evidence/tc-5403-facts.txt"` prints `1` and `grep -c '^method POST$' "$RUN_DIR/evidence/tc-5403-facts.txt"` prints `1`  
**And** the reply body is the Agent header, then the DM's one point — verify: `grep -c '^body head \*\*\[Nahida · Delivery Manager\]\*\*$' "$RUN_DIR/evidence/tc-5403-facts.txt"` prints `1` and `grep -c '^body next True$' "$RUN_DIR/evidence/tc-5403-facts.txt"` prints `1`  
**And** the call opened no PR-level comment — verify: `grep -c '^issue comments 0$' "$RUN_DIR/evidence/tc-5403-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
