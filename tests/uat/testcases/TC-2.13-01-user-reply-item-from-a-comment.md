# TC-2.13-01: The User's comment on an Escalation becomes a `user-reply` item

Proves Story 2.13 acceptance criterion 1: each runner loop polls the comments of every open Escalation
with `gh issue view --json comments`; each new comment by `user_github_login` becomes one
`inbox.item` of `user-reply` for the opener, the opener is woken, and the cursor in `github-watch.json`
moves; a comment any other account wrote, the Factory's own copy included, is not an answer.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-17`)

**Host / environment**: a scratch home `/tmp/cfuat-213/home` served by the real `runner_app.py` from a
scratch runtime copy, whose App token is a stand-in (`uat-token-N`) and whose `factory.toml` holds
`user_github_login = "octocat"`. `$RUN_DIR/bin/gh` is the stateful stand-in `fake-gh.py`; a case seeds a
comment into it. GitHub, the keychain and the product repo are never touched.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)
- [ ] The stand-in `gh` is first on `PATH` (verify: `command -v gh` prints `/tmp/cfuat-213/bin/gh`)

---

### TC-2.13-01: one item, one wake, one moved cursor

**Priority**: Critical
**Design Ref**: `02-factory-records/inbox.item.md`; `01-project-structure/modules.md` `WatchGitHubUseCase`;
`04-egress-api/github.md` "GitHub watch"; `06-data-modeling/github-watch.schema.json`; AD-14; D21; FR-18

**Given** an open Escalation the Delivery Manager opened on issue 60  
**And** the User's answer on that issue, and a comment the Factory bot wrote  
**When** the runner's `loop` timer polls the Escalation  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-21301-open.json"
{"request_id": "delivery-manager:escalation:uat:watch", "escalation_kind": "decision", "question": "Should a locked account unlock by itself after 15 minutes?", "context": "The Lab built a timer.", "options": ["Unlock after 15 minutes", "Admin unlocks only"], "recommendation": "Unlock after 15 minutes", "default": "The Story waits", "default_safe": false, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: Unlock after 15 minutes.", "The Factory goes on with: Admin unlocks only."]}
JSON
cat "$RUN_DIR/evidence/tc-21301-open.json"
# The opener must be a live idle session for the wake to ring its bell; a bare `sleep` stands in for it.
sleep 900 >/dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-21301-dm-pid.txt"
SESSION_PID=$(cat "$RUN_DIR/evidence/tc-21301-dm-pid.txt") \
  python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper"
python3 - "$RUN_DIR/evidence/tc-21301-open.json" "$UAT_GH_STATE" <<'PY'
import json, sys
from datetime import UTC, datetime
opened = json.load(open(sys.argv[1], encoding="utf-8"))["data"]
issue = str(opened["issue"])
state = json.load(open(sys.argv[2], encoding="utf-8"))
now = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
state["comments"].setdefault(issue, [])
state["comments"][issue].append(
    {
        "id": 2001,
        "url": f"https://github.com/acme/uat213/issues/{issue}#issuecomment-2001",
        "body": "unlock after 15 min is fine",
        "author": {"login": "octocat"},
        "createdAt": now,
    }
)
state["comments"][issue].append(
    {
        "id": 2002,
        "url": f"https://github.com/acme/uat213/issues/{issue}#issuecomment-2002",
        "body": "**[Domain Keeper · Delivery Manager]**\n\nthe Factory's own copy",
        "author": {"login": "celestia-factory[bot]"},
        "createdAt": now,
    }
)
json.dump(state, open(sys.argv[2], "w", encoding="utf-8"), indent=2)
print("seeded issue", issue, "user comment 2001 and bot comment 2002")
PY
```  
**Then** the runner reads the comments and writes one `user-reply` item for the opener  
**And** the opener is rung  
**And** the cursor of that issue is the User's comment time

### TC-2.13-01 (second part): one loop later the comment is reported once

**Priority**: Critical

**Given** the item, the bell and the moved cursor  
**When** the `loop` timer runs again  
```bash
. "$RUN_DIR/env.sh"
sleep 65
cat "$FACTORY_HOME/gate/state/.factory/github-watch.json"
grep -h '"ref":"' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-21301-items.jsonl"
cat "$RUN_DIR/evidence/tc-21301-items.jsonl"
cat "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" > "$RUN_DIR/evidence/tc-21301-bell.txt"
cat "$RUN_DIR/evidence/tc-21301-bell.txt"
grep '"issue", "view"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21301-call.jsonl"
python3 - "$RUN_DIR/evidence/tc-21301-items.jsonl" "$RUN_DIR/evidence/tc-21301-bell.txt" \
  "$RUN_DIR/evidence/tc-21301-call.jsonl" "$FACTORY_HOME/gate/state/.factory/github-watch.json" \
  "$RUN_DIR/evidence/tc-21301-open.json" "$UAT_GH_STATE" <<'PY'
import json, os, sys
items = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
bells = [line for line in open(sys.argv[2], encoding="utf-8").read().splitlines() if line.strip()]
[calls] = [json.loads(line) for line in open(sys.argv[3], encoding="utf-8")]
cursor = json.load(open(sys.argv[4], encoding="utf-8"))
issue = json.load(open(sys.argv[5], encoding="utf-8"))["data"]["issue"]
state = json.load(open(os.environ["UAT_GH_STATE"], encoding="utf-8"))
seeded = [row for row in state["comments"][str(issue)] if row["id"] == 2001][0]
mine = [item for item in items if str(issue) in item["ref"]]
print("reply-items:", len(mine), [(item["item"], item["to"], item["ref"]) for item in mine])
print("summary:", mine[0]["summary"] if mine else None)
print("bell-lines:", len(bells), bells[:1])
print("call:", calls["argv"], "token:", calls["token"], "config:", calls["config_dir"])
entry = [row for row in cursor["escalations"] if row["issue"] == issue]
print("cursor:", entry, "is-the-user-comment-time:", bool(entry) and entry[0]["seen_until"] == seeded["createdAt"])
print("cursor-fields:", sorted(cursor), "silver-prs:", cursor["silver_prs"])
PY
```  
**Then** exactly one `user-reply` item names the User's comment, and none names the Factory bot's  
**And** the item is for the opener and points at the comment URL, copying none of its words  
**And** the bell holds exactly one wake line  
**And** the call is `gh issue view 60 --json comments --repo acme/uat213`, with `GH_TOKEN` set and `GH_CONFIG_DIR` in the Factory home  
**And** `github-watch.json` holds `issues_since`, `escalations`, `silver_prs` and `updated_at`, and its one entry for issue 60 names the User's comment time as `seen_until`

### TC-2.13-01 (third part): the next loop reports nothing new

**Priority**: High

**Given** the cursor moved past the User's comment  
**When** the `loop` timer runs once more  
```bash
. "$RUN_DIR/env.sh"
sleep 65
grep -h '"ref":"' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-21301-items-again.jsonl"
cat "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" > "$RUN_DIR/evidence/tc-21301-bell-again.txt"
python3 - "$RUN_DIR/evidence/tc-21301-items.jsonl" "$RUN_DIR/evidence/tc-21301-items-again.jsonl" \
  "$RUN_DIR/evidence/tc-21301-bell.txt" "$RUN_DIR/evidence/tc-21301-bell-again.txt" <<'PY'
import sys
before = open(sys.argv[1], encoding="utf-8").read().splitlines()
after = open(sys.argv[2], encoding="utf-8").read().splitlines()
bells_before = open(sys.argv[3], encoding="utf-8").read().splitlines()
bells_after = open(sys.argv[4], encoding="utf-8").read().splitlines()
print("items:", len(before), "->", len(after))
print("bell-lines:", len(bells_before), "->", len(bells_after))
PY
```  
**Then** the item count and the bell-line count did not grow  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-21301-dm-pid.txt")" 2>/dev/null || true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-17/summary.md`.
