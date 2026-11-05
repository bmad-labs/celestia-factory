# TC-5.8-03: A User review on a waiting Silver PR becomes one `user-review` item

Proves Story 5.8 acceptance criterion 2 (`epics.md:1636-1639`, `04-egress-api/github.md:45,91-96`,
`designs/README.md:230` D21, FR-34, AD-12): the runner's loop reads the reviews and the comments of every
parked Silver PR, each new message from the User becomes one `inbox.item` of `user-review` for the Delivery
Manager and one wake, and a second loop writes nothing.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-16/`), 9/9 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in
`gh` answers `gh pr view --json reviews` from `gh-state.json`'s `reviews`, so the case seeds the User's
review there. One tick of the runner's 60 s loop carries the item.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.8-03: one review raises one item and the second loop raises none

**Priority**: Critical
**Design Ref**: `modules/observing/usecases/watch_github_usecase.py` `_watch_silver`;
`shared/domain/rules/github_watch.py` `new_reviews` and `review_item`; `04-egress-api/github.md:45`;
D21; FR-34

**Given** a harness home, a parked Silver PR 51, and one review the User submitted  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5803-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
from datetime import UTC, datetime
factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "runs/5-8").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-8/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0583-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "delivery-manager", "kind": "run.state-changed",
    "request_id": f"seed:5-8:parked:{sha[:12]}", "story_id": "5-8",
    "from": "grading", "to": "parked", "lab_id": "lab-1", "sha": sha, "pr": 51,
    "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-8/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0583-7000-8000-000000000002", "time": "2026-11-05T09:01:00Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-8", "pr": 51, "sha": sha, "grade": "silver", "failed_checks": [],
    "risk_flags": [{"flag": "always-review", "path": "src/auth/login.py"}],
}) + "\n", encoding="utf-8")
(factory / "github-watch.json").write_text(json.dumps({
    "issues_since": "2026-11-05T09:00:00Z",
    "escalations": [], "silver_prs": [], "plan_prs": [],
    "updated_at": "2026-11-05T09:00:00Z",
}), encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-8-silver", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None}
state["reviews"] = [{
    "id": "PRR_kwDOUAT518",
    "author": {"login": "octocat"},
    "state": "APPROVED",
    "submittedAt": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
}]
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded one User review on PR 51")
PY
for path in runs/5-8/state.jsonl runs/5-8/grades.jsonl github-watch.json; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
python3 -c 'import json,pathlib,sys; p=pathlib.Path(sys.argv[1]); print(sum(1 for l in p.read_text().splitlines() if json.loads(l).get("item") == "user-review") if p.exists() else 0)' \
  "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-5803-before.txt"
# The records and their journal lines are written while the runner is down; `start-harness.sh` kills the
# running process and starts one that reads the journal from disk, so the seed is not a stray.
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5803-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5803-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5803-session.txt"
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5803-harness.txt"` prints `1`)  
**And** the DM's inbox log held no `user-review` item before the restart (verify: `cat "$RUN_DIR/evidence/tc-5803-before.txt"` prints `0`)  

**When** one 60 s loop runs  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
INBOX="$FACTORY/agents/delivery-manager/inbox.jsonl"
for _ in $(seq 1 25); do
  python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("item") == "user-review"))' \
    "$INBOX" 2>/dev/null | grep -q 1 && break
  sleep 5
done
python3 - "$INBOX" > "$RUN_DIR/evidence/tc-5803-items.txt" 2>&1 <<'PY'
import json, pathlib, sys
rows = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines()]
items = [row for row in rows if row.get("item") == "user-review"]
print("user-review", len(items))
for item in items:
    print("to", item["to"])
    print("kind", item["kind"], "item", item["item"])
    print("summary", item["summary"])
    print("ref", item["ref"])
PY
cat "$RUN_DIR/evidence/tc-5803-items.txt"
```  
**Then** the DM's inbox log holds one `user-review` item (verify: `grep -c '^user-review 1$' "$RUN_DIR/evidence/tc-5803-items.txt"` prints `1`)  
**And** the item is written to the DM (verify: `grep -c '^to delivery-manager$' "$RUN_DIR/evidence/tc-5803-items.txt"` prints `1`)  
**And** the item names the review's state and id, and points at the PR (verify: `grep -c 'APPROVED' "$RUN_DIR/evidence/tc-5803-items.txt"` prints `1`, `grep -c 'PRR_kwDOUAT518' "$RUN_DIR/evidence/tc-5803-items.txt"` prints `1`, and `grep -c '^ref https://github.com/acme/uat37/pull/51$' "$RUN_DIR/evidence/tc-5803-items.txt"` prints `1`)  

**When** a second 60 s loop reads the same review  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sleep 70
python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l).get("item") == "user-review"))' \
  "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-5803-count-again.txt"
python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))["silver_prs"]))' \
  "$FACTORY/github-watch.json" > "$RUN_DIR/evidence/tc-5803-cursor.txt"
cat "$RUN_DIR/evidence/tc-5803-count-again.txt" "$RUN_DIR/evidence/tc-5803-cursor.txt"
```  
**Then** the log still holds one `user-review` item (verify: `cat "$RUN_DIR/evidence/tc-5803-count-again.txt"` prints `1`)  
**And** the cursor names PR 51 (verify: `grep -c '"pr": 51' "$RUN_DIR/evidence/tc-5803-cursor.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
