# TC-2.11-03: `celestia comment` posts once, replies in a review thread, and repeats safely

Proves Story 2.11 acceptance criterion 2 for comments: a PR comment and a review-thread reply run the `gh`
commands from `04-egress-api/github.md` with the App token and the Factory `GH_CONFIG_DIR`, the body on stdin
with the header and the marker, and a retry returns the comment the first call wrote.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: the same scratch home and stand-in GitHub as TC-2.11-01.

## Preconditions

- [ ] PR 42 exists in the stand-in GitHub (verify: `grep -c '"pr", "create"' "$UAT_GH_LOG"` is at least `1`)

---

### TC-2.11-03: one comment on PR 42, with the Delivery Manager's marker

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Comment on an issue or PR", `agent.comment.md`, AD-16

**Given** a shell registered as the Delivery Manager  
**When** it comments on PR 42  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21103-comment.json"
{"request_id": "delivery-manager:comment:uat:1", "target": "pr", "number": 42, "text": "The Story has no audit criterion."}
JSON
cat "$RUN_DIR/evidence/tc-21103-comment.json"
grep '"issue", "comment"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21103-comment-call.jsonl"
```
**Then** the answer is `ok` with the comment id and its URL  
**And** the call is `issue comment 42 --body-file - --repo acme/uat211`, with the Factory token and config folder  
**And** the body starts with `**[Domain Keeper · Delivery Manager]**` and ends with `<!-- factory-agent=delivery-manager; key=comment:pr-42:<12 hex> -->`  

### TC-2.11-03 (second part): the same request id returns the same comment and posts nothing

**Priority**: Critical

**Given** the comment the first call posted  
**When** the same call runs again  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
grep -c '"issue", "comment"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21103-comments-before.txt"
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21103-comment-again.json"
{"request_id": "delivery-manager:comment:uat:1", "target": "pr", "number": 42, "text": "The Story has no audit criterion."}
JSON
cat "$RUN_DIR/evidence/tc-21103-comment-again.json"
grep -c '"issue", "comment"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21103-comments-after.txt"
```
**Then** the answer names the first comment id  
**And** the comment count did not change — verify: `diff "$RUN_DIR/evidence/tc-21103-comments-before.txt" "$RUN_DIR/evidence/tc-21103-comments-after.txt"` prints nothing  
**And** the lookup read the comments — verify: `grep '"issue", "view", "42"' "$UAT_GH_LOG"` holds a line for this call  

### TC-2.11-03 (third part): a reply in a review thread goes through `gh api`

**Priority**: Critical

**Given** the review comment `1001` on PR 42  
**When** the Delivery Manager replies to it  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21103-reply.json"
{"request_id": "delivery-manager:reply:uat:1", "target": "pr", "number": 42, "text": "Agreed, it moves to a new Story.", "in_reply_to": 1001}
JSON
cat "$RUN_DIR/evidence/tc-21103-reply.json"
grep '/replies' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21103-reply-call.jsonl"
```
**Then** the answer is `ok` with a review-comment id and its `#discussion_r` URL  
**And** the call is `gh api repos/acme/uat211/pulls/42/comments/1001/replies --method POST --input -`  
**And** the stdin is JSON whose `body` holds the header, the text and the marker  
**And** the lookup read the review comments first — verify: the log holds `…/pulls/42/comments --paginate` before the reply  

### TC-2.11-03 (fourth part): a review reply on an issue is refused as input

**Priority**: High

**Given** a `target` of `issue` with `in_reply_to`  
**When** the comment runs  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-21103-reply-on-issue.json"
{"request_id": "delivery-manager:reply:uat:2", "target": "issue", "number": 60, "text": "A reply.", "in_reply_to": 1001}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21103-reply-on-issue-exit.txt"
cat "$RUN_DIR/evidence/tc-21103-reply-on-issue.json"
```
**Then** the answer is `invalid` with `CF101`, naming `in_reply_to`, and the exit code is `2`  

**Cleanup**:
```bash
true
```

## Observed

1. The comment answered `{"comment_id": 1003, "url": "…/issues/42#issuecomment-1003"}`; the `gh` call was
   `issue comment 42 --body-file -` with `uat-token-1`, and the body was `**[Domain Keeper · Delivery
   Manager]**\n\nThe Story has no audit criterion.\n\n<!-- factory-agent=delivery-manager;
   key=comment:pr-42:… -->`.
2. The retry answered 1003 again after one `issue view 42 --json comments`, and the `issue comment` count
   did not move.
3. The thread reply answered `{"comment_id": 2001, "url": "…/pull/42#discussion_r2001"}` after
   `api repos/acme/uat211/pulls/42/comments --paginate` and
   `api repos/acme/uat211/pulls/42/comments/1001/replies --method POST --input -`, whose stdin was
   `{"body": "**[Domain Keeper · Delivery Manager]**\n\nAgreed…\n\n<!-- … -->"}`.
4. `target: issue` with `in_reply_to` was `CF101`, exit `2`, and reached no `gh` call.
