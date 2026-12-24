# TC-2.13-03: `celestia decision record` writes the record, the copy and the answer

Proves Story 2.13 acceptance criterion 2: an Agent that heard the User answer runs
`celestia decision record` with the question, the User's words and where they were said;
`decision.recorded` is appended to `.factory/decisions.jsonl` with the bound Agent id, the runner posts a
copy on the related issue or PR, and a linked Escalation gets `escalation.answered`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-17`)

**Host / environment**: the same scratch home as TC-2.13-01. The issue is real (the stand-in `gh`), the
record store is the runner's, and the copy is the one `gh issue comment` writes.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)

---

### TC-2.13-03: the answer becomes a Decision Record and a copy

**Priority**: Critical
**Design Ref**: `02-factory-records/decision.recorded.md`; `02-factory-records/escalation.answered.md`;
`03-ingress-api/rpc/agent.decision.record.md`; `04-egress-api/github.md` "Comment on an issue or PR";
FR-18; AD-14; AD-16

**Given** the Delivery Manager heard the User answer on Escalation issue 62  
**When** it runs `celestia decision record` with the question, the words and where they were said  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21303-open.json"
{"request_id": "delivery-manager:escalation:uat:decision", "escalation_kind": "decision", "question": "Should a locked account unlock by itself after 15 minutes?", "context": "The Lab built a timer.", "options": ["Unlock after 15 minutes", "Admin unlocks only"], "recommendation": "Unlock after 15 minutes", "default": "The Story waits", "default_safe": false, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: Unlock after 15 minutes.", "The Factory goes on with: Admin unlocks only."]}
JSON
cat "$RUN_DIR/evidence/tc-21303-open.json"
python3 - "$RUN_DIR/evidence/tc-21303-open.json" <<'PY'
import json, sys
opened = json.load(open(sys.argv[1], encoding="utf-8"))["data"]
request = {
    "request_id": "delivery-manager:decision:uat:62",
    "subject": "escalation",
    "question": "Should a locked account unlock by itself after 15 minutes?",
    "user_words": "unlock after 15 min is fine",
    "where": f"https://github.com/acme/uat213/issues/{opened['issue']}#issuecomment-2001",
    "escalation_id": opened["escalation_id"],
}
json.dump(request, open(sys.argv[1].replace("open", "request"), "w", encoding="utf-8"))
print(json.dumps(request))
PY
celestia decision record < "$RUN_DIR/evidence/tc-21303-request.json" > "$RUN_DIR/evidence/tc-21303-record.json"
cat "$RUN_DIR/evidence/tc-21303-record.json"
grep '"issue", "comment"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21303-call.jsonl"
python3 - "$RUN_DIR/evidence/tc-21303-call.jsonl" "$RUN_DIR/evidence/tc-21303-record.json" \
  "$RUN_DIR/evidence/tc-21303-open.json" "$FACTORY_HOME/gate/state/.factory/decisions.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
[calls] = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
answer = json.load(open(sys.argv[2], encoding="utf-8"))["data"]
opened = json.load(open(sys.argv[3], encoding="utf-8"))["data"]
[decision] = [json.loads(line) for line in open(sys.argv[4], encoding="utf-8")]
answered = [json.loads(line) for line in open(sys.argv[5], encoding="utf-8") if '"escalation.answered"' in line]
body = calls["stdin"]
print("call:", calls["argv"])
print("body-first-line:", body.splitlines()[0])
print("words-quoted:", "> unlock after 15 min is fine" in body)
print("answer-first:", body.index("**The User's answer, recorded**") < body.index("**Question:**"))
print("marker:", [line for line in body.splitlines() if line.startswith("<!--")])
print("record:", decision["kind"], decision["agent"], decision["subject"])
print("words:", decision["user_words"], "| where:", decision["where"])
print("copy-on-the-issue:", decision["copy_url"].startswith(
    f"https://github.com/acme/uat213/issues/{opened['issue']}#issuecomment-"))
print("answer-names-the-copy:", answer["copy_url"] == decision["copy_url"])
print("answer-names-the-record:", answer["decision_id"] == decision["id"])
print("linked-to-the-escalation:", decision["escalation_id"] == opened["escalation_id"])
print("answered:", [(row["agent"], row["escalation_id"] == decision["escalation_id"],
                     row["decision_id"] == decision["id"]) for row in answered])
PY
```  
**Then** the answer is `ok` with the record id and the copy URL  
**And** the call is `gh issue comment 62 --body-file - --repo acme/uat213`, with `GH_TOKEN` set and `GH_CONFIG_DIR` in the Factory home  
**And** the copy starts with `**[Domain Keeper · Delivery Manager]**`, quotes the User's words, puts the answer before the question, and ends with the `factory-agent` marker  
**And** one `decision.recorded` line names the bound id, the subject, the question, the words and where they were said, and the copy URL the call answered  
**And** one `escalation.answered` line links that Escalation to that decision  

### TC-2.13-03 (second part): the same request id writes no second record and no second comment

**Priority**: High

**Given** the Decision Record of the first call  
**When** the same call runs again  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
grep -c '"issue", "comment"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21303-comments-before.txt"
celestia decision record < "$RUN_DIR/evidence/tc-21303-request.json" > "$RUN_DIR/evidence/tc-21303-again.json"
cat "$RUN_DIR/evidence/tc-21303-again.json"
grep -c '"issue", "comment"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21303-comments-after.txt"
echo "comments $(cat "$RUN_DIR/evidence/tc-21303-comments-before.txt") -> $(cat "$RUN_DIR/evidence/tc-21303-comments-after.txt")"
python3 - "$FACTORY_HOME/gate/state/.factory/decisions.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
decisions = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
answered = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8") if '"escalation.answered"' in line]
print("decisions:", len(decisions), "answered:", len(answered))
PY
```  
**Then** the answer names the first decision id and the first copy URL  
**And** the `issue comment` count did not change, and there is still one decision and one answer  

### TC-2.13-03 (third part): a shell outside a session records nothing

**Priority**: Critical

**Given** a process the runner never started  
**When** it runs `celestia decision record`  
```bash
. "$RUN_DIR/env.sh"
celestia decision record < "$RUN_DIR/evidence/tc-21303-request.json" > "$RUN_DIR/evidence/tc-21303-user.json"
echo "exit=$?" > "$RUN_DIR/evidence/tc-21303-user-exit.txt"
cat "$RUN_DIR/evidence/tc-21303-user.json" "$RUN_DIR/evidence/tc-21303-user-exit.txt"
```  
**Then** the answer is `refused` with `CF207` and the exit code is `3`  

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-17/summary.md`.
