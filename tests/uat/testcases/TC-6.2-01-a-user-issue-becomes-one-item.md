# TC-6.2-01: A new issue the User files becomes one `user-issue` item

Proves Story 6.2 acceptance criterion 1 (`epics.md:1713-1717`, FR-14, D21): the runner's `loop` GitHub
watch reads the issues filed by `user_github_login`, writes one `inbox.item` (`user-issue`) for the
Delivery Manager, and moves `issues_since`. An issue whose body carries the Factory marker writes
nothing, and a second loop writes no second item.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in
`gh` answers `issue list --author octocat` from `gh-state.json`'s `issues`, with `title`, `createdAt`,
`author` and `body`; the scratch config holds `user_github_login = "octocat"`. One tick of the
runner's 60 s loop carries the item.

**Harness gate**: Control YES — the case seeds the stand-in `gh` and lets the real runner read it.
Observation YES — it reads the DM's `inbox.jsonl`, `github-watch.json` and the `gh` call log, never the
product's own report. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.2-01: one item, the cursor moves, and the Factory's own issue is ignored

**Priority**: Critical
**Design Ref**: `modules/observing/usecases/watch_github_usecase.py` `_watch_issues`;
`shared/domain/rules/github_watch.py` `new_issues` and `issue_item`; `04-egress-api/github.md:48`;
D21; FR-14

**Given** a harness home, one issue the User filed, and one Factory-marked issue by the same login  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6201-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 - "$UAT_GH_STATE" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
filed = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
state["issues"] = [
    {"number": 63, "url": "https://github.com/acme/uat37/issues/63",
     "title": "The login page is blank", "createdAt": filed,
     "author": {"login": "octocat"},
     "body": "The login page is blank after a wrong password.\n\nOpen /login and try any password."},
    {"number": 64, "url": "https://github.com/acme/uat37/issues/64",
     "title": "The login flow is ready to try", "createdAt": filed,
     "author": {"login": "octocat"},
     "body": "The login flow now works on staging.\n\n<!-- factory-agent=delivery-manager; key=release:6.1 -->"},
]
pathlib.Path(sys.argv[1]).write_text(json.dumps(state, indent=2), encoding="utf-8")
print(filed)
PY
python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(sum(1 for l in p.read_text().splitlines() if json.loads(l).get("item") == "user-issue") if p.exists() else 0)' \
  "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-6201-before.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6201-session.txt" 2>&1
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6201-harness.txt"` prints `1`)  
**And** the DM held no `user-issue` item before the seed (verify: `cat "$RUN_DIR/evidence/tc-6201-before.txt"` prints `0`)  

**When** one 60 s loop reads the issues the User filed  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
INBOX="$FACTORY/agents/delivery-manager/inbox.jsonl"
for _ in $(seq 1 25); do
  python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("item") == "user-issue"))' \
    "$INBOX" 2>/dev/null | grep -q 1 && break
  sleep 5
done
python3 - "$INBOX" "$FACTORY/github-watch.json" > "$RUN_DIR/evidence/tc-6201-items.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines()]
items = [row for row in rows if row.get("item") == "user-issue"]
watch = json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8"))
print("user-issue", len(items))
for item in items:
    print("to", item["to"])
    print("id", item["request_id"])
    print("ref", item["ref"])
    print("summary", item["summary"])
print("cursor", watch["issues_since"])
PY
cat "$RUN_DIR/evidence/tc-6201-items.txt"
grep '"issue", "list"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-6201-call.jsonl"
cat "$RUN_DIR/evidence/tc-6201-call.jsonl"
```  
**Then** the DM's inbox holds exactly one `user-issue` item (verify: `grep -c '^user-issue 1$' "$RUN_DIR/evidence/tc-6201-items.txt"` prints `1`)  
**And** the item is keyed by the issue number and sent to the DM (verify: `grep -c '^id runner:user-issue:63$' "$RUN_DIR/evidence/tc-6201-items.txt"` prints `1` and `grep -c '^to delivery-manager$' "$RUN_DIR/evidence/tc-6201-items.txt"` prints `1`)  
**And** it points at the User's issue (verify: `grep -c '^ref https://github.com/acme/uat37/issues/63$' "$RUN_DIR/evidence/tc-6201-items.txt"` prints `1`)  
**And** its summary names the title and the body excerpt (verify: `grep -c '^summary .*The login page is blank' "$RUN_DIR/evidence/tc-6201-items.txt"` prints `1` and `grep -c 'after a wrong password' "$RUN_DIR/evidence/tc-6201-items.txt"` prints `1`)  
**And** the Factory-marked issue 64 wrote no item (verify: `grep -c 'issue:64' "$RUN_DIR/evidence/tc-6201-items.txt"` prints `0`)  
**And** the cursor moved to the issues' creation time (verify: `grep -c "^cursor $(python3 -c 'import json,pathlib,sys; print(json.loads(pathlib.Path(sys.argv[1]).read_text())["issues"][0]["createdAt"])' "$UAT_GH_STATE")$" "$RUN_DIR/evidence/tc-6201-items.txt"` prints `1`)  
**And** the call named the User as the author (verify: `grep -c '"--author", "octocat"' "$RUN_DIR/evidence/tc-6201-call.jsonl"` prints `1`)  

**When** a second 60 s loop reads the same issues  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sleep 70
python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("item") == "user-issue"))' \
  "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-6201-count-again.txt"
cat "$RUN_DIR/evidence/tc-6201-count-again.txt"
```  
**Then** the log still holds one `user-issue` item (verify: `cat "$RUN_DIR/evidence/tc-6201-count-again.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
