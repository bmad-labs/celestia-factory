# TC-5.8-05: A change request goes back to the Lab and spends no Review Cycle

Proves Story 5.8 acceptance criterion 4 (`epics.md:1642-1645`,
`designs/README.md:177`, AD-11, FR-8): when the User asks for changes on a waiting Silver PR, the Delivery
Manager writes one fix list, claims the Story from `parked`, which spends no Review Cycle, and answers the
User's point in one PR-level comment.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-14/`), 9/9 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The stand-in `gh`
records every `issue comment` the case posts, so the PR-level answer is read from `gh-state.json`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-5.8-05: the claim from `parked` spends no Review Cycle and one comment answers the User

**Priority**: Critical
**Design Ref**: `designs/README.md:177` "parked → claimed"; `shared/domain/entities/run.py`
`REVIEW_CYCLE_MOVES`; `modules/github_writes/usecases/post_comment_usecase.py`; AD-11; FR-8

**Given** a harness home, a parked Silver PR 51, and the User's `user-review` item  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5805-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The grade and the fix loop share one design.
    approved_by: 0199a6f0-0580-7000-8000-000000000580
stories:
  - id: 5-8
    unit: epic-5
    title: Silver PRs wait for the User
    kind: feature
    depends_on: []
    touches: ["src/auth/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-8
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
(factory / "runs/5-8").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-8/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0585-7000-8000-000000000001", "time": "2026-11-05T09:02:00Z",
    "agent": "delivery-manager", "kind": "run.state-changed",
    "request_id": f"seed:5-8:parked:{sha[:12]}", "story_id": "5-8",
    "from": "grading", "to": "parked", "lab_id": "lab-1", "sha": sha, "pr": 51,
    "lab_loop": 0, "review_cycle": 1,
}) + "\n", encoding="utf-8")
(factory / "runs/5-8/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0585-7000-8000-000000000002", "time": "2026-11-05T09:01:00Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-8", "pr": 51, "sha": sha, "grade": "silver", "failed_checks": [],
    "risk_flags": [{"flag": "always-review", "path": "src/auth/login.py"}],
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-8-silver", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None}
state["comments"] = {"51": [{
    "id": 4101,
    "url": "https://github.com/acme/uat37/pull/51#issuecomment-4101",
    "body": "The lock should expire after 15 minutes, not stay forever.",
    "author": {"login": "octocat"},
    "createdAt": "2026-11-05T09:10:00Z",
}]}
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
inbox = factory / "agents/delivery-manager/inbox.jsonl"
inbox.parent.mkdir(parents=True, exist_ok=True)
inbox.write_text(json.dumps({
    "id": "0199a6f0-0585-7000-8000-000000000003", "time": "2026-11-05T09:10:05Z",
    "agent": "runner", "kind": "inbox.item",
    "request_id": "runner:user-review:4101", "to": "delivery-manager", "item": "user-review",
    "ref": "https://github.com/acme/uat37/pull/51#issuecomment-4101",
    "summary": "The User commented on Silver PR #51. Read the comment, then record the decision.",
}) + "\n", encoding="utf-8")
print("seeded parked silver at review_cycle 1, and the DM's user-review item")
PY
for path in runs/5-8/state.jsonl runs/5-8/grades.jsonl agents/delivery-manager/inbox.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-5805-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5805-session.txt"
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5805-harness.txt"` prints `1`)  
**And** the run reads `review_cycle` 1 at `parked` (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"], r["review_cycle"])' "$FACTORY/runs/5-8/state.jsonl"` prints `parked 1`)  
**And** the DM's inbox log holds the User's `user-review` item (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(sum(1 for r in rows if r.get("item") == "user-review"))' "$FACTORY/agents/delivery-manager/inbox.jsonl"` prints `1`)  

**When** the Delivery Manager writes the fix list, claims the Story, and answers the User  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
celestia handover write <<'JSON' > "$RUN_DIR/evidence/tc-5805-fix-list.json" 2>&1
{"request_id": "delivery-manager:handover:5-8:silver-fix", "scope": "story", "story_id": "5-8", "text": "The User asks for a 15-minute lock expiry. Add the expiry to src/auth/login.py, keep the lock, and record the reset in the Story's tests. Verdict 1, the expiry line, has no thread id: answer at PR level."}
JSON
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5805-claim.json" 2>&1
{"request_id": "delivery-manager:run:5-8:claimed:silver-fix", "story_id": "5-8", "to": "claimed", "lab_id": "lab-1", "pr": 51}
JSON
celestia comment <<'JSON' > "$RUN_DIR/evidence/tc-5805-comment.json" 2>&1
{"request_id": "delivery-manager:comment:51:silver-change:1", "target": "pr", "number": 51, "text": "You are right: the lock should expire after 15 minutes. The Lab gets that change and the PR is graded again."}
JSON
python3 - "$FACTORY" "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-5805-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
factory, gh_state = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = [json.loads(line) for line in (factory / "runs/5-8/state.jsonl").read_text().splitlines()]
print("moves", [(row["from"], row["to"]) for row in rows])
print("review_cycle", rows[-1]["review_cycle"])
state = json.loads(gh_state.read_text(encoding="utf-8"))
posted = state["comments"]["51"][-1]
print("comment", posted["body"].splitlines()[0], posted["url"])
PY
cat "$RUN_DIR/evidence/tc-5805-fix-list.json" "$RUN_DIR/evidence/tc-5805-claim.json" \
  "$RUN_DIR/evidence/tc-5805-comment.json" "$RUN_DIR/evidence/tc-5805-facts.txt"
```  
**Then** the fix list is written (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-5805-fix-list.json"` prints `ok`)  
**And** the claim is accepted (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-5805-claim.json"` prints `ok`)  
**And** the last move is `parked claimed` (verify: `grep -c "moves \[('grading', 'parked'), ('parked', 'claimed')\]" "$RUN_DIR/evidence/tc-5805-facts.txt"` prints `1`)  
**And** the claim spent no Review Cycle (verify: `grep -c '^review_cycle 1$' "$RUN_DIR/evidence/tc-5805-facts.txt"` prints `1`)  
**And** the PR holds one Agent comment that answers the point (verify: `grep -c '^comment \*\*\[Domain Keeper · Delivery Manager\]\*\*' "$RUN_DIR/evidence/tc-5805-facts.txt"` prints `1`)  
**And** the comment was posted at PR level with the AD-16 marker (verify: `python3 -c 'import json,sys; body=json.load(open(sys.argv[1]))["comments"]["51"][-1]["body"]; print("factory-agent=delivery-manager" in body)' "$UAT_GH_STATE"` prints `True`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
