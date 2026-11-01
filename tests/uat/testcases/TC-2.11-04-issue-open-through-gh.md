# TC-2.11-04: `celestia issue open` writes the issue, its label and the User as assignee

Proves Story 2.11 acceptance criterion 2 for issues: the runner runs `gh issue create` with the App token and
the Factory `GH_CONFIG_DIR`, the body on stdin with the header and the marker, looks the key up first, and
assigns the User only for the Roles `github.md` names.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: the same scratch home as TC-2.11-01. The scratch `factory.toml` holds
`user_github_login = "octocat"`.

## Preconditions

- [ ] The scratch config loads (verify: `celestia status` from the User's own shell answers `ok`, not `CF604`)

---

### TC-2.11-04: the Delivery Manager's release issue carries `factory:release` and the User

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Open issue" and "Field sources", `agent.issue.open.md`, AD-16

**Given** a shell registered as the Delivery Manager  
**When** it opens the release report with `assign_user: true`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia issue open <<'JSON' > "$RUN_DIR/evidence/tc-21104-issue.json"
{"request_id": "delivery-manager:release:uat", "title": "The login MVP is ready to try", "body": "## What was built\nLockout.", "labels": ["factory:release"], "assign_user": true}
JSON
cat "$RUN_DIR/evidence/tc-21104-issue.json"
grep '"issue", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21104-issue-call.jsonl"
```
**Then** the answer is `ok` with the issue number and its URL  
**And** the call is `gh issue create --title … --body-file - --label factory:release --assignee octocat --repo acme/uat211`  
**And** the body starts with `**[Domain Keeper · Delivery Manager]**` and ends with `<!-- factory-agent=delivery-manager; key=issue:delivery-manager:<12 hex> -->`  

### TC-2.11-04 (second part): the same request id returns the same issue, and the lookup used the App

**Priority**: Critical

**Given** the issue the first call opened  
**When** the same call runs again  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
grep -c '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21104-issues-before.txt"
celestia issue open <<'JSON' > "$RUN_DIR/evidence/tc-21104-issue-again.json"
{"request_id": "delivery-manager:release:uat", "title": "The login MVP is ready to try", "body": "## What was built\nLockout.", "labels": ["factory:release"], "assign_user": true}
JSON
cat "$RUN_DIR/evidence/tc-21104-issue-again.json"
grep -c '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21104-issues-after.txt"
grep '"issue", "list"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-21104-lookup.jsonl"
```
**Then** the answer names the first issue number  
**And** the `issue create` count did not change — verify: `diff` of the two counts prints nothing  
**And** the lookup asked for the Factory App's issues — verify: the record's argv holds `--app celestia-factory --state all --limit 50`  

### TC-2.11-04 (third part): another Role may not assign the User

**Priority**: High

**Given** a Dev Agent, which `github.md` does not name  
**When** it opens an issue with `assign_user: true`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Sucrose" >/dev/null
celestia issue open <<'JSON' > "$RUN_DIR/evidence/tc-21104-dev-assign.json"
{"request_id": "lab-1-dev:issue:uat", "title": "A question", "body": "Why?", "assign_user": true}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21104-dev-assign-exit.txt"
cat "$RUN_DIR/evidence/tc-21104-dev-assign.json"
```
**Then** the answer is `refused` with `CF201`, the exit code is `3`, and no `issue create` line holds `lab-1-dev:issue:uat`  

**Cleanup**:
```bash
true
```

## Observed

1. The issue answered `{"issue": 60, "url": "https://github.com/acme/uat211/issues/60"}`. The stand-in's
   stored issue held label `["factory:release"]`, `assignee: "octocat"`, and the body `**[Domain Keeper ·
   Delivery Manager]**\n\n## What was built\nLockout.\n\n<!-- factory-agent=delivery-manager;
   key=issue:delivery-manager:d837f8b8e5c7 -->`.
2. The retry answered 60 again after `issue list --app celestia-factory --state all --limit 50 --json
   number,url,body`; the `issue create` count did not move.
3. The Dev Agent's assign request was `CF201`, exit `3`, and reached no `gh` call.
