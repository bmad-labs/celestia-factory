# TC-2.12-01: `celestia escalation open` asks one question the User understands in 30 seconds

Proves Story 2.12 acceptance criteria 1 and 2: the Delivery Manager opens one GitHub issue assigned to
`user_github_login` with label `factory:escalation`, the plain question as the title (at most 120
characters), the short context with the code quoted inline, the options, the recommendation, the default,
`default_safe` and a deadline (24 h unless given); `escalation.opened` is written after the issue exists; a
retry with the same request id opens no second issue.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-16`)

**Host / environment**: a scratch home `/tmp/cfuat-212/home` served by the real `runner_app.py` from a
scratch runtime copy, whose App token is a stand-in (`uat-token-N`) and whose `factory.toml` holds
`user_github_login = "octocat"`. `$RUN_DIR/bin/gh` is the stateful stand-in `fake-gh.py`; GitHub, the
keychain and the product repo are never touched.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)
- [ ] The stand-in `gh` is first on `PATH` (verify: `command -v gh` prints `/tmp/cfuat-212/bin/gh`)

---

### TC-2.12-01: the DM's rescue opens one issue with the FR-17 fields

**Priority**: Critical
**Design Ref**: `02-factory-records/escalation.opened.md`; `03-ingress-api/rpc/agent.escalation.open.md`;
`04-egress-api/github.md` "Open issue" and "Field sources"; FR-17, FR-20

**Given** a shell registered as the Delivery Manager  
**When** it opens a rescue about code, with `deadline_hours: 6`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
FENCE="$(printf '`%.0s' 1 2 3)"
python3 - "$RUN_DIR/evidence/tc-21201-request.json" "$FENCE" <<'PY'
import json, sys
fence = sys.argv[2]
request = {
    "request_id": "delivery-manager:escalation:uat:rescue",
    "escalation_kind": "rescue",
    "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?",
    "context": "PR 42 failed review 5 times. The Lab built a timer:\n"
               f"{fence}py\nif attempts >= 5: lock_until = now + timedelta(minutes=15)\n{fence}",
    "options": ["Unlock after 15 minutes", "Admin unlocks only"],
    "option_effects": ["A locked user can sign in again by itself.", "A locked user asks an admin."],
    "recommended_option": 1,
    "work": "The Factory builds the sign-in page of the shop.",
    "steps": ["Write the code", "Review the code", "You decide", "Merge the code"],
    "current_step": 3,
    "recommendation": "Unlock after 15 minutes",
    "default": "Story 1-2 waits; other Stories go on",
    "default_safe": False,
    "deadline_hours": 6,
    "story_id": "1-2",
    "pr": 42,
}
json.dump(request, open(sys.argv[1], "w", encoding="utf-8"))
PY
celestia escalation open < "$RUN_DIR/evidence/tc-21201-request.json" > "$RUN_DIR/evidence/tc-21201-open.json"
cat "$RUN_DIR/evidence/tc-21201-open.json"
grep '"issue", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21201-call.jsonl"
python3 - "$RUN_DIR/evidence/tc-21201-call.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" <<'PY'
import json, sys
[call] = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
argv, body = call["argv"], call["stdin"]
print("repo:", argv[argv.index("--repo") + 1])
print("token:", call["token"], "config-dir:", call["config_dir"])
print("title:", argv[argv.index("--title") + 1])
print("title-length:", len(argv[argv.index("--title") + 1]))
print("labels:", [argv[i + 1] for i, word in enumerate(argv) if word == "--label"])
print("assignee:", argv[argv.index("--assignee") + 1])
print("header:", body.splitlines()[0])
print("code-quoted:", body.count(chr(96) * 3) == 4
      and "lock_until = now + timedelta(minutes=15)" in body)
print("order:", [part for part in
                 sorted(("**The question**", "**Your reply**", "**Why we recommend reply 1**",
                         "**If you do not answer**", "flowchart LR", "**What the Factory was doing**",
                         "**The problem**", "<details>"), key=body.find)
                 if part in body])
row = json.loads(open(sys.argv[2], encoding="utf-8").read().splitlines()[-1])
print("record:", row["kind"], row["agent"], row["issue"], row["escalation_kind"], row["default_safe"])
print("deadline-hours:", (row["deadline"] > row["time"]) and "later")
PY
```  
**Then** the answer is `ok` with the issue number, its URL and a deadline  
**And** the call is `gh issue create --title … --body-file - --label factory:escalation --assignee octocat --repo acme/uat212`, with `GH_TOKEN` set and `GH_CONFIG_DIR` in the Factory home  
**And** the title is the plain question and its length is at most 120  
**And** the body starts with `**[Domain Keeper · Delivery Manager]**`, quotes the timer inline in a `py` block, and holds the eight parts in this order: question, reply table, reason, default, picture, work, problem, `Technical details`  
**And** the record is one `escalation.opened` whose `agent` is `delivery-manager`, whose `issue` is that number, whose `default_safe` is `false`, and whose deadline is after its own time  

### TC-2.12-01 (second part): the same request id opens no second issue

**Priority**: Critical

**Given** the issue the first call opened  
**When** the same call runs again  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
grep -c '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21201-creates-before.txt"
celestia escalation open < "$RUN_DIR/evidence/tc-21201-request.json" > "$RUN_DIR/evidence/tc-21201-again.json"
cat "$RUN_DIR/evidence/tc-21201-again.json"
grep -c '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21201-creates-after.txt"
diff "$RUN_DIR/evidence/tc-21201-creates-before.txt" "$RUN_DIR/evidence/tc-21201-creates-after.txt" \
  > "$RUN_DIR/evidence/tc-21201-creates.diff"
echo "creates: $(cat "$RUN_DIR/evidence/tc-21201-creates-after.txt")"
cat "$RUN_DIR/evidence/tc-21201-creates.diff"
```  
**Then** the answer names the first issue number and its URL  
**And** the `issue create` count did not change — the `diff` printed nothing  

### TC-2.12-01 (third part): a question over 120 characters keeps a 120-character title

**Priority**: High

**Given** a question of 300 characters  
**When** the same DM opens it  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
question="$(python3 -c 'print("Should the Factory " + "x" * 279 + "?")')"
celestia escalation open <<JSON > "$RUN_DIR/evidence/tc-21201-long.json"
{"request_id": "delivery-manager:escalation:uat:long", "escalation_kind": "decision", "question": "$question", "context": "A long question.", "options": ["Yes", "No"], "recommendation": "Yes", "default": "No", "default_safe": true, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: Yes.", "The Factory goes on with: No."]}
JSON
cat "$RUN_DIR/evidence/tc-21201-long.json"
grep '"issue", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21201-long-call.jsonl"
python3 - "$RUN_DIR/evidence/tc-21201-long-call.jsonl" <<'PY'
import json, sys
[call] = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
title = call["argv"][call["argv"].index("--title") + 1]
print("title-length:", len(title), "endswith-ellipsis:", title.endswith("…"))
PY
```  
**Then** the answer is `ok`  
**And** the title is 120 characters and ends with `…`  

### TC-2.12-01 (fourth part): the same request id with other words is refused

**Priority**: High

**Given** the first request id  
**When** the DM sends it with another question  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21201-reused.json"
{"request_id": "delivery-manager:escalation:uat:rescue", "escalation_kind": "rescue", "question": "Another question?", "context": "PR 42 failed review 5 times.", "options": ["a", "b"], "recommendation": "a", "default": "a", "default_safe": true, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: a.", "The Factory goes on with: b."]}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21201-reused-exit.txt"
cat "$RUN_DIR/evidence/tc-21201-reused.json" "$RUN_DIR/evidence/tc-21201-reused-exit.txt"
```  
**Then** the answer is `invalid` with `CF104` and the exit code is `2`  

**Cleanup**:
```bash
true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-16/summary.md`.
