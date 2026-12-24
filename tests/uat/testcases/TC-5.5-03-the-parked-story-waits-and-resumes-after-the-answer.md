# TC-5.5-03: The parked Story waits and resumes after the answer

Proves Story 5.5 acceptance criterion 4 and the spec's `PARK_WAITS` and `ANSWER_BACK` rows
(`epics.md:1561-1565`, `designs/README.md:180`, AD-20, FR-11): with the rescue Escalation open, the park
writes one `reviewing → parked` move with both counters unchanged and the Story's worktree entry reads
`parked: true`; the User's comment on the issue becomes one `user-reply` item to the Delivery Manager and one
wake; and the resume after the Decision Record lands as `parked → claimed` with `review_cycle` still 5, so no
Review Cycle is spent.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-08/`), 15/15 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. `$RUN_DIR/bin/gh` is the stateful stand-in `fake-gh.py`, whose `comments` map the case seeds
with the User's answer. No real GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.5-03 (first part): the park keeps both counters and marks the worktree

**Priority**: Critical
**Design Ref**: `designs/README.md:180` "reviewing → parked"; `modules/story/usecases/set_run_state_usecase.py`
`_park`; `modules/delivery/usecases/park_story_usecase.py`; AD-11, AD-20

**Given** a harness home, the Story `5-5` at `reviewing` with 5 cycles spent, its worktree entry, and the open rescue Escalation  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5503-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5503-harness.txt"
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
    reason: The review loop and the rescue share one design.
    approved_by: 0199a6f0-0550-7000-8000-000000000550
stories:
  - id: 5-5
    unit: epic-5
    title: Rescue after five Review Cycles
    kind: feature
    depends_on: []
    touches: ["src/review/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-5
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
STAGING_SHA=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
WORKTREE="$FACTORY_HOME/work/lab-1/story-5-5"
git clone --quiet "$UAT_ORIGIN" "$WORKTREE"
git -C "$WORKTREE" switch --quiet -c story/5-5-rescue
HEAD_SHA=$(git -C "$WORKTREE" rev-parse HEAD)
python3 - "$FACTORY" "$STAGING_SHA" "$PR_SHA" "$WORKTREE" "$HEAD_SHA" <<'PY'
import json, pathlib, sys
factory, staging, pr_sha, worktree, head = pathlib.Path(sys.argv[1]), *sys.argv[2:]
rows = [
    (None, "claimed", "delivery-manager", {"lab_id": "lab-1", "sha": staging}),
    ("claimed", "building", "lab-1-dev", {}),
    ("building", "validating", "lab-1-validator", {"lab_id": "lab-1", "sha": pr_sha}),
    ("validating", "reviewing", "review-lead", {"lab_id": "lab-1", "sha": pr_sha}),
]
state = factory / "runs/5-5/state.jsonl"
state.parent.mkdir(parents=True, exist_ok=True)
lines = []
for index, (before, after, agent, extra) in enumerate(rows):
    row = {
        "id": f"0199a6f0-0553-7000-8000-0000000005{index:02d}",
        "time": f"2026-11-04T09:0{index}:00Z",
        "agent": agent,
        "kind": "run.state-changed",
        "request_id": f"seed:5-5:{after}",
        "story_id": "5-5",
        "from": before,
        "to": after,
        "lab_loop": 0,
        "review_cycle": 5,
        **extra,
    }
    lines.append(json.dumps(row) + "\n")
state.write_text("".join(lines), encoding="utf-8")
worktrees = factory / "worktrees.json"
worktrees.write_text(json.dumps({
    "updated_at": "2026-11-04T09:03:00Z",
    "worktrees": [{
        "path": worktree, "kind": "story", "owner": "lab-1-dev", "lab_id": "lab-1",
        "story_id": "5-5", "branch": "story/5-5-rescue", "head": head, "dirty": False,
    }],
}), encoding="utf-8")
print("seeded 4 moves at review_cycle 5, head", head)
PY
for path in runs/5-5/state.jsonl worktrees.json; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
  > "$RUN_DIR/evidence/tc-5503-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5503-session.txt"
celestia escalation open <<'JSON' > "$RUN_DIR/evidence/tc-5503-open.json" 2>&1
{"request_id": "delivery-manager:escalation:5-5:rescue", "escalation_kind": "rescue", "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?", "context": "PR 55 failed review 5 times. The Review Lead reads PRD FR-12 as admin-only; the Lab built a timer.", "options": ["Unlock after 15 minutes", "Admin unlocks only"], "recommendation": "Unlock after 15 minutes", "default": "Story 5-5 waits; other Stories go on", "default_safe": false, "story_id": "5-5", "pr": 55, "work": "The Factory builds the sign-in page of the shop.", "steps": ["Write the code", "Review the code", "You decide", "Merge the code"], "current_step": 3, "recommended_option": 1, "option_effects": ["The Factory goes on with: Unlock after 15 minutes.", "The Factory goes on with: Admin unlocks only."]}
JSON
cat "$RUN_DIR/evidence/tc-5503-open.json"
python3 - "$FACTORY/escalations.jsonl" > "$RUN_DIR/evidence/tc-5503-record-shape.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
opened = [row for row in rows if row["kind"] == "escalation.opened"]
row = opened[0] if opened else {}
print("opened:", len(opened), row.get("escalation_kind"), row.get("story_id"), row.get("pr"))
PY
cat "$RUN_DIR/evidence/tc-5503-record-shape.txt"
```  
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-5503-harness.txt"` prints `3`)  
**And** the worktree entry is on `story/5-5-rescue` and not yet parked (verify: `python3 -c 'import json,sys; e=json.load(open(sys.argv[1]))["worktrees"][0]; print(e["branch"], "parked" in e)' "$FACTORY/worktrees.json"` prints `story/5-5-rescue False`)  
**And** the rescue Escalation is open (verify: `grep -c '^opened: 1 rescue 5-5 55$' "$RUN_DIR/evidence/tc-5503-record-shape.txt"` prints `1`)  

**When** the Delivery Manager parks the Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
ISSUE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["issue"])' \
  "$RUN_DIR/evidence/tc-5503-open.json")
celestia run set <<JSON > "$RUN_DIR/evidence/tc-5503-park.json" 2>&1
{"request_id": "delivery-manager:run:5-5:parked:1", "story_id": "5-5", "to": "parked", "reason": "rescue Escalation $ISSUE waits for the User"}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-5503-park.json"
cat "$RUN_DIR/evidence/tc-5503-park.json"
tail -n 1 "$FACTORY/runs/5-5/state.jsonl" > "$RUN_DIR/evidence/tc-5503-park-record.json"
cp "$FACTORY/worktrees.json" "$RUN_DIR/evidence/tc-5503-worktrees.json"
python3 - "$RUN_DIR/evidence/tc-5503-park-record.json" "$RUN_DIR/evidence/tc-5503-worktrees.json" \
  > "$RUN_DIR/evidence/tc-5503-park-facts.txt" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))
entry = json.load(open(sys.argv[2], encoding="utf-8"))["worktrees"][0]
print("move:", record["from"], record["to"])
print("counters:", record["review_cycle"], record["lab_loop"])
print("parked:", entry["parked"], entry["branch"])
PY
cat "$RUN_DIR/evidence/tc-5503-park-facts.txt"
```  
**Then** the park answered `ok` with exit code `0` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5503-park.json"` prints `1` and `grep -c '^exit=0$' "$RUN_DIR/evidence/tc-5503-park.json"` prints `1`)  
**And** one `reviewing → parked` record was written (verify: `grep -c '^move: reviewing parked$' "$RUN_DIR/evidence/tc-5503-park-facts.txt"` prints `1`)  
**And** neither counter changed (verify: `grep -c '^counters: 5 0$' "$RUN_DIR/evidence/tc-5503-park-facts.txt"` prints `1`)  
**And** the worktree entry reads `parked: true` on the same branch (verify: `grep -c '^parked: True story/5-5-rescue$' "$RUN_DIR/evidence/tc-5503-park-facts.txt"` prints `1`)  

### TC-5.5-03 (second part): the User's answer reaches the Delivery Manager

**Priority**: Critical
**Design Ref**: `02-factory-records/inbox.item.md`; `04-egress-api/github.md` "GitHub watch";
`modules/observing/usecases/watch_github_usecase.py:128-132`; FR-18

**Given** the open rescue Escalation on an issue and a live idle session of the Delivery Manager  
**When** the User comments on that issue and the runner's `loop` timer polls it  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
sleep 900 >/dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-5503-dm-pid.txt"
SESSION_PID=$(cat "$RUN_DIR/evidence/tc-5503-dm-pid.txt") \
  python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
  > "$RUN_DIR/evidence/tc-5503-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5503-dm-session.txt"
python3 - "$RUN_DIR/evidence/tc-5503-open.json" "$UAT_GH_STATE" <<'PY'
import json, sys
from datetime import UTC, datetime
opened = json.load(open(sys.argv[1], encoding="utf-8"))["data"]
issue = str(opened["issue"])
state = json.load(open(sys.argv[2], encoding="utf-8"))
now = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
state["comments"].setdefault(issue, []).append(
    {
        "id": 5501,
        "url": f"https://github.com/acme/uat37/issues/{issue}#issuecomment-5501",
        "body": "unlock after 15 minutes is fine; keep the timer",
        "author": {"login": "octocat"},
        "createdAt": now,
    }
)
json.dump(state, open(sys.argv[2], "w", encoding="utf-8"), indent=2)
print("seeded the User's comment 5501 on issue", issue)
PY
sleep 65
grep -h '"ref":"' "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-5503-items.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" \
  "$RUN_DIR/evidence/tc-5503-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence/tc-5503-items.jsonl" "$RUN_DIR/evidence/tc-5503-bell.txt" \
  > "$RUN_DIR/evidence/tc-5503-answer-facts.txt" <<'PY'
import json, sys
items = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
try:
    bell = open(sys.argv[2], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
replies = [item for item in items if item["kind"] == "inbox.item" and item["item"] == "user-reply"]
print("reply:", len(replies), replies[0]["to"] if replies else None, replies[0]["item"] if replies else None)
print("wakes:", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-5503-answer-facts.txt"
```  
**Then** exactly one `user-reply` item is for the Delivery Manager (verify: `grep -c '^reply: 1 delivery-manager user-reply$' "$RUN_DIR/evidence/tc-5503-answer-facts.txt"` prints `1`)  
**And** the runner rang its doorbell once (verify: `grep -c '^wakes: 1$' "$RUN_DIR/evidence/tc-5503-answer-facts.txt"` prints `1`)  

### TC-5.5-03 (third part): the resume keeps the five cycles

**Priority**: Critical
**Design Ref**: `designs/README.md:182` "parked → claimed"; `shared/domain/rules/can_claim.py`
`REVIEW_STATES` and the rescue a parked Story at the cap needs; `modules/story/usecases/set_run_state_usecase.py`;
FR-11

**Given** the Decision Record for the User's answer  
**When** the Delivery Manager records it and claims the Story back  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
# Part 2 rebound the DM to its idle `sleep` pid; a second registration with this shell's pid puts the
# caller back on the shell that runs these two calls (AD-2).
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
  > "$RUN_DIR/evidence/tc-5503-part3-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5503-part3-session.txt"
ESCALATION_ID=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["escalation_id"])' \
  "$RUN_DIR/evidence/tc-5503-open.json")
ISSUE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["issue"])' \
  "$RUN_DIR/evidence/tc-5503-open.json")
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-5503-decision.json" 2>&1
{"request_id": "delivery-manager:decision:5-5:rescue", "subject": "escalation", "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?", "user_words": "unlock after 15 minutes is fine; keep the timer", "where": "https://github.com/acme/uat37/issues/$ISSUE#issuecomment-5501", "escalation_id": "$ESCALATION_ID"}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-5503-decision.json"
cat "$RUN_DIR/evidence/tc-5503-decision.json"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5503-resume.json" 2>&1
{"request_id": "delivery-manager:run:5-5:resume:1", "story_id": "5-5", "to": "claimed", "lab_id": "lab-1"}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-5503-resume.json"
cat "$RUN_DIR/evidence/tc-5503-resume.json"
tail -n 1 "$FACTORY/runs/5-5/state.jsonl" > "$RUN_DIR/evidence/tc-5503-resume-record.json"
python3 - "$RUN_DIR/evidence/tc-5503-resume-record.json" > "$RUN_DIR/evidence/tc-5503-resume-facts.txt" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))
print("move:", record["from"], record["to"], record["lab_id"])
print("counters:", record["review_cycle"], record["lab_loop"])
PY
cat "$RUN_DIR/evidence/tc-5503-resume-facts.txt"
```  
**Then** the Decision Record answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5503-decision.json"` prints `1`)  
**And** the claim answered `ok` with exit code `0` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5503-resume.json"` prints `1` and `grep -c '^exit=0$' "$RUN_DIR/evidence/tc-5503-resume.json"` prints `1`)  
**And** one `parked → claimed` record landed in the same Lab (verify: `grep -c '^move: parked claimed lab-1$' "$RUN_DIR/evidence/tc-5503-resume-facts.txt"` prints `1`)  
**And** the resume spent no Review Cycle and no Lab loop (verify: `grep -c '^counters: 5 0$' "$RUN_DIR/evidence/tc-5503-resume-facts.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
