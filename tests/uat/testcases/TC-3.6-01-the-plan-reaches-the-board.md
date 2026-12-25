# TC-3.6-01: `SyncBoardCommand` puts the plan on the Progress Board

Proves Story 3.6 acceptance criteria 1, 2 and 3: after a merged Plan PR the runner opens one issue per
Story (label `factory:story`), adds each to `board_project_number`, sets the `Epic` and `Order` fields,
caches the ids in `.factory/board.json`, writes no BMAD file and sets no status, and a second sync adds no
duplicate issue or item.

**Status**: PASS (run `2026-11-02-11`)

**Host / environment**: a fresh copy of the TC-3.5-03 harness
(`tests/uat/run/2026-11-02-09/`), laid out for repo `acme/uat36` on `/tmp/cfuat-36`: a scratch home
`$FACTORY_HOME` served by the real `runner_app.py --home /tmp/cfuat-36/home --repo acme/uat36`, whose
App token is a stand-in (`uat-token-N`), whose `factory.toml` holds `user_github_login = "octocat"` and
`board_project_number = 3`, and whose `work/po` worktree is on `plan/epic-3` from a local bare
`origin.git`. The runner's merge tree `$FACTORY_HOME/gate/merge` is a detached worktree of
`origin/staging` — the tree `SyncBoardCommand` resets and reads.

`$RUN_DIR/bin/gh` is the stateful stand-in `fake-gh.py` of that run, adapted for this case:

- `project view`, `project field-list`, `project field-create`, `project item-add` and
  `project item-edit` answer from `$UAT_BOARD_STATE` and update it, so a second call sees the field,
  the issue and the item the first one made.
- `pr merge` also moves the local bare origin's `staging` to the merged head
  (`git --git-dir "$UAT_ORIGIN" update-ref refs/heads/staging <head>`): the real merge lands on
  GitHub's `staging`, and the runner reads the plan from `origin/staging`.
- every call appends its `argv`, `GH_TOKEN` and time to `$UAT_GH_LOG`.

The sync is not part of the merge: `publishing`'s `loop` timer sends `SyncBoardCommand` when `board.json`
is behind the last `request.done` of a merge, so every part below waits up to 180 s for the next tick and its paced
writes before it reads the board.

`env.sh` exports `UAT_BOARD_STATE=/tmp/cfuat-36/board-state.json` and
`UAT_ORIGIN=/tmp/cfuat-36/origin.git` besides the TC-3.5-03 variables. Copy `env.sh`,
`write-session.py`, `fake-gh.py`, `setup.py` and `start-harness.sh` from that run folder and change the
paths and the repo name. No real board, no product repo and no keychain item are read.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)  
- [ ] The stand-in `gh` is first on `PATH` (verify: `command -v gh` prints `$RUN_DIR/bin/gh`)  
- [ ] `$UAT_BOARD_STATE` names project `3` with a `Status` field and its two options, and no `Epic` or `Order` field  
- [ ] `$FACTORY_HOME/gate/merge` exists (verify: `git -C "$FACTORY_HOME/gate/merge" rev-parse --is-inside-work-tree` prints `true`)  
- [ ] No board cache yet (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/board.json" && echo fresh` prints `fresh`)  
- [ ] The stand-in tracks what it answered, so a second call sees the field, the issue and the item it created  

---

### TC-3.6-01: one issue, one item and two fields for every Story

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-11 board row, AD-14 "Progress Board"; `designs/04-egress-api/github.md` board rows and the `HTTP 403` row; `designs/06-data-modeling/board.schema.json`; `designs/01-project-structure/modules.md` `SyncBoardCommand`; FR-6; `epics.md` Story 3.6

**Given** a `factory-plan.yaml` with one `project` unit and one `quick` unit, a board with no `Epic` and no `Order` field, and a shell registered as `delivery-manager`  
**When** the DM merges Plan PR 51  
```bash
. "$RUN_DIR/env.sh"
cd "$FACTORY_HOME/work/po"
mkdir -p .ai-aftifacts/specs/spec-password-reset
cat > .ai-aftifacts/implementation-artifacts/factory-plan.yaml <<'YAML'
version: 1
work_units:
  - id: epic-3
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
  - id: spec-password-reset
    flow: quick
    path: .ai-aftifacts/specs/spec-password-reset/SPEC.md
    reason: One small, self-contained requirement.
stories:
  - id: 3-5
    unit: epic-3
    title: Read-back, Plan PR and the User's approval
    kind: feature
    depends_on: []
    touches: ["runtime/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-5
        sha256: 9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c
  - id: 3-6
    unit: epic-3
    title: The plan on the GitHub Progress Board
    kind: feature
    depends_on: ["3-5"]
    touches: ["runtime/celestia/modules/publishing/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-6
        sha256: 9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c
  - id: password-reset.1
    unit: spec-password-reset
    title: Reset password by email link
    kind: feature
    depends_on: ["3-6"]
    touches: ["src/auth/reset/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-14
        sha256: 9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c
YAML
cat > .ai-aftifacts/planning-artifacts/epics.md <<'MD'
# Epic List

### Epic 3: Hand over a Blueprint, get an approved plan on GitHub

The User points the Factory at a Blueprint.

### Story 3.5: Read-back, Plan PR and the User's approval

As the User,
I want the plan read back to me before it merges.

### Story 3.6: The plan on the GitHub Progress Board

As the User,
I want every Epic and Story to show on my board.
MD
cat > .ai-aftifacts/specs/spec-password-reset/SPEC.md <<'MD'
# Password reset by email

Why it exists.
MD
cat > .ai-aftifacts/specs/spec-password-reset/stories.yaml <<'YAML'
- id: "1"
  title: Reset password by email link
  description: >-
    Send a one-use link to the User's email.
YAML
git add .ai-aftifacts
git -c user.name=uat -c user.email=uat@example.com commit -q -m "plan/epic-3: the Epic 3 plan"
git push -q origin plan/epic-3
git rev-parse HEAD > "$RUN_DIR/evidence/tc-3601-head.txt"
HEAD=$(cat "$RUN_DIR/evidence/tc-3601-head.txt")
python3 - "$UAT_GH_STATE" "$HEAD" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat36/pull/51", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("stand-in PR 51 at", sys.argv[2])
PY
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-3601-decision.json"
{"request_id": "po:decision:plan-51", "subject": "split", "approves": true, "question": "Approve the Epic 3 plan?", "user_words": "yes", "where": "https://github.com/acme/uat36/pull/51", "pr": 51, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3601-decision.json"
```
The next block is a new shell, registered as the Delivery Manager: the PO's own shell cannot ask for the
merge (`CF201`).
```bash
. "$RUN_DIR/env.sh"
HEAD=$(cat "$RUN_DIR/evidence/tc-3601-head.txt")
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3601-merge.json"
{"request_id": "delivery-manager:request:merge:51:$HEAD", "action": "merge", "pr": 51, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3601-merge.json"
# The sync arrives on the next `loop` tick: up to 60 s, plus the paced writes; 180 s is the budget.
for _ in $(seq 1 36); do
  test -e "$FACTORY_HOME/gate/state/.factory/board.json" && break
  sleep 5
done
cat "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-3601-requests.jsonl"
grep '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3601-issues.jsonl"
grep '"project", "item-add"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3601-items.jsonl"
grep '"project", "item-edit"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3601-fields.jsonl"
grep '"project", "field-create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3601-created.jsonl"
cat "$RUN_DIR/evidence/tc-3601-issues.jsonl" "$RUN_DIR/evidence/tc-3601-items.jsonl" \
  "$RUN_DIR/evidence/tc-3601-fields.jsonl" "$RUN_DIR/evidence/tc-3601-created.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/board.json" "$RUN_DIR/evidence/tc-3601-board.json"
git -C "$FACTORY_HOME/gate/merge" status --porcelain > "$RUN_DIR/evidence/tc-3601-tree.txt"
cat "$RUN_DIR/evidence/tc-3601-board.json" "$RUN_DIR/evidence/tc-3601-tree.txt"
python3 - "$FACTORY_HOME/gate/state/.factory/requests.jsonl" "$UAT_GH_LOG" <<'PY'
import json, sys
from datetime import datetime
done = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8") if '"request.done"' in line][-1]
calls = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
first = next(call for call in calls if call["argv"][:1] == ["project"])
done_time = datetime.fromisoformat(done["time"].replace("Z", "+00:00")).timestamp()
print("request.done:", done["time"], "first project call:", first["time"], first["argv"])
assert done_time <= first["time"], "the board sync ran before request.done was written"
print("the board sync ran after request.done")
PY
```  
**Then** the merge answers `accepted`, and the `request.done` record's time is at or before the first `project` call in `$UAT_GH_LOG`, so the merge did not wait for the board  
**And** three `issue create` calls run, one for Story `3-5`, `3-6` and `password-reset.1`, each with `--label factory:story` and the title `<story id>: <Story title>`  
**And** one `project item-add 3` runs per issue URL, with `--owner octocat`  
**And** two `project field-create` calls run, `--name Epic --data-type TEXT` and `--name Order --data-type NUMBER`  
**And** every item gets one `project item-edit --text "epic-3 · Hand over a Blueprint, get an approved plan on GitHub"` or, for the quick Story, `--text "spec-password-reset · Password reset by email"`  
**And** every item gets one `project item-edit --number <1-based order>`, the orders being `1`, `2` and `3`  
**And** no `project item-edit` carries `--single-select-option-id`, so no status is written  
**And** `board.json` holds `owner`, `project_number: 3`, `project_id`, `status_field_id`, `status_options`, `epic_field_id`, `order_field_id`, three `items[]` entries and `synced_at`  
**And** `git status --porcelain` in the runner's staging tree prints nothing  

### TC-3.6-01 (second part): the same plan again adds no issue and no item

**Priority**: Critical

**Given** the board and cache of the first part, and a second Plan PR 52 on `plan/epic-3b` that changes only the `reason:` of the `epic-3` unit and no Story  
**When** the DM merges it with a new request id  
```bash
. "$RUN_DIR/env.sh"
BEFORE_ISSUES=$(grep -c '"issue", "create"' "$UAT_GH_LOG")
BEFORE_ITEMS=$(grep -c '"project", "item-add"' "$UAT_GH_LOG")
BEFORE_EDITS=$(grep -c '"project", "item-edit"' "$UAT_GH_LOG")
printf 'BEFORE_ISSUES=%s\nBEFORE_ITEMS=%s\nBEFORE_EDITS=%s\n' "$BEFORE_ISSUES" "$BEFORE_ITEMS" "$BEFORE_EDITS" \
  > "$RUN_DIR/evidence/tc-3601-counts-2-before.env"
cat "$RUN_DIR/evidence/tc-3601-counts-2-before.env"
cd "$FACTORY_HOME/work/po"
# The first merge put `approved_by` on `staging`; a Plan PR must branch from it, or the merge answers CF402.
git fetch -q origin
git reset --hard -q origin/staging
git checkout -q -b plan/epic-3b
python3 - .ai-aftifacts/implementation-artifacts/factory-plan.yaml <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
old = "reason: Several Stories share one design."
assert text.count(old) == 1
open(path, "w", encoding="utf-8").write(text.replace(old, "reason: Several Stories share one design and one board."))
PY
git add .ai-aftifacts/implementation-artifacts/factory-plan.yaml
git -c user.name=uat -c user.email=uat@example.com commit -q -m "plan/epic-3b: one plan reason"
git push -q origin plan/epic-3b
git rev-parse HEAD > "$RUN_DIR/evidence/tc-3601-head-2.txt"
HEAD2=$(cat "$RUN_DIR/evidence/tc-3601-head-2.txt")
python3 - "$UAT_GH_STATE" "$HEAD2" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 52, "url": "https://github.com/acme/uat36/pull/52", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3b", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("stand-in PR 52 at", sys.argv[2])
PY
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-3601-decision-52.json"
{"request_id": "po:decision:plan-52", "subject": "split", "approves": true, "question": "Approve the Epic 3 plan?", "user_words": "yes", "where": "https://github.com/acme/uat36/pull/52", "pr": 52, "sha": "$HEAD2", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3601-decision-52.json"
```
The next block is a new shell, registered as the Delivery Manager.
```bash
. "$RUN_DIR/env.sh"
. "$RUN_DIR/evidence/tc-3601-counts-2-before.env"
HEAD2=$(cat "$RUN_DIR/evidence/tc-3601-head-2.txt")
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3601-merge-again.json"
{"request_id": "delivery-manager:request:merge:52:$HEAD2", "action": "merge", "pr": 52, "sha": "$HEAD2", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3601-merge-again.json"
# The sync of PR 52 arrives on the next tick and sets both fields on all three Stories again; 180 s is the budget.
for _ in $(seq 1 36); do
  test "$(grep -c '"project", "item-edit"' "$UAT_GH_LOG")" -ge "$((BEFORE_EDITS + 6))" && break
  sleep 5
done
AFTER_ISSUES=$(grep -c '"issue", "create"' "$UAT_GH_LOG")
AFTER_ITEMS=$(grep -c '"project", "item-add"' "$UAT_GH_LOG")
AFTER_EDITS=$(grep -c '"project", "item-edit"' "$UAT_GH_LOG")
printf 'issues: %s -> %s\nitems: %s -> %s\nedits: %s -> %s\n' "$BEFORE_ISSUES" "$AFTER_ISSUES" \
  "$BEFORE_ITEMS" "$AFTER_ITEMS" "$BEFORE_EDITS" "$AFTER_EDITS" > "$RUN_DIR/evidence/tc-3601-counts-2.txt"
cat "$RUN_DIR/evidence/tc-3601-counts-2.txt"
cp "$FACTORY_HOME/gate/state/.factory/board.json" "$RUN_DIR/evidence/tc-3601-board-after-2.json"
cat "$RUN_DIR/evidence/tc-3601-board-after-2.json"
```  
**Then** the `issue create` count is the same as after the first part  
**And** the `project item-add` count is the same as after the first part  
**And** the `project item-edit` count grows by six, because both fields are set on all three Stories again  
**And** `board.json` still holds the same three `items[]` entries, with the same `issue` and `item_id` values  

### TC-3.6-01 (third part): a Story the plan gains gets one new issue and one new item

**Priority**: High

**Given** the board and cache of the second part, and a third Plan PR 53 on `plan/epic-3c` that adds Story `3-7` and no other change  
**When** the DM merges it with a new request id  
```bash
. "$RUN_DIR/env.sh"
BEFORE_ISSUES=$(grep -c '"issue", "create"' "$UAT_GH_LOG")
BEFORE_ITEMS=$(grep -c '"project", "item-add"' "$UAT_GH_LOG")
printf 'BEFORE_ISSUES=%s\nBEFORE_ITEMS=%s\n' "$BEFORE_ISSUES" "$BEFORE_ITEMS" \
  > "$RUN_DIR/evidence/tc-3601-counts-3-before.env"
cat "$RUN_DIR/evidence/tc-3601-counts-3-before.env"
cd "$FACTORY_HOME/work/po"
# The second merge put `approved_by` on `staging` again; branch from it, or the merge answers CF402.
git fetch -q origin
git reset --hard -q origin/staging
git checkout -q -b plan/epic-3c
cat >> .ai-aftifacts/implementation-artifacts/factory-plan.yaml <<'YAML'
  - id: 3-7
    unit: epic-3
    title: The retry that keeps its place
    kind: feature
    depends_on: ["3-6"]
    touches: ["runtime/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd.md
        anchor: fr-6
        sha256: 9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c9f2c
YAML
git add .ai-aftifacts/implementation-artifacts/factory-plan.yaml
git -c user.name=uat -c user.email=uat@example.com commit -q -m "plan/epic-3c: add Story 3-7"
git push -q origin plan/epic-3c
git rev-parse HEAD > "$RUN_DIR/evidence/tc-3601-head-3.txt"
HEAD3=$(cat "$RUN_DIR/evidence/tc-3601-head-3.txt")
python3 - "$UAT_GH_STATE" "$HEAD3" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 53, "url": "https://github.com/acme/uat36/pull/53", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3c", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("stand-in PR 53 at", sys.argv[2])
PY
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-3601-decision-53.json"
{"request_id": "po:decision:plan-53", "subject": "split", "approves": true, "question": "Approve the Epic 3 plan?", "user_words": "yes", "where": "https://github.com/acme/uat36/pull/53", "pr": 53, "sha": "$HEAD3", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3601-decision-53.json"
```
The next block is a new shell, registered as the Delivery Manager.
```bash
. "$RUN_DIR/env.sh"
. "$RUN_DIR/evidence/tc-3601-counts-3-before.env"
HEAD3=$(cat "$RUN_DIR/evidence/tc-3601-head-3.txt")
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3601-merge-3.json"
{"request_id": "delivery-manager:request:merge:53:$HEAD3", "action": "merge", "pr": 53, "sha": "$HEAD3", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3601-merge-3.json"
# The sync of PR 53 arrives on the next tick and opens the one new issue; 180 s is the budget.
for _ in $(seq 1 36); do
  test "$(grep -c '"issue", "create"' "$UAT_GH_LOG")" -gt "$BEFORE_ISSUES" && break
  sleep 5
done
AFTER_ISSUES=$(grep -c '"issue", "create"' "$UAT_GH_LOG")
AFTER_ITEMS=$(grep -c '"project", "item-add"' "$UAT_GH_LOG")
printf 'issues: %s -> %s\nitems: %s -> %s\n' "$BEFORE_ISSUES" "$AFTER_ISSUES" "$BEFORE_ITEMS" "$AFTER_ITEMS" \
  > "$RUN_DIR/evidence/tc-3601-counts-3.txt"
cat "$RUN_DIR/evidence/tc-3601-counts-3.txt"
grep '"issue", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-3601-last-issue.jsonl"
cat "$RUN_DIR/evidence/tc-3601-last-issue.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/board.json" "$RUN_DIR/evidence/tc-3601-board-after-3.json"
python3 - "$RUN_DIR/evidence/tc-3601-board-after-3.json" <<'PY'
import json, sys
board = json.load(open(sys.argv[1], encoding="utf-8"))
print("items-after:", [(item["story_id"], item["issue"]) for item in board["items"]])
PY
```  
**Then** the issue count grows by exactly one, and the last `issue create` is Story `3-7`  
**And** the item count grows by exactly one, and `board.json` holds four `items[]` entries, one per Story of the merged plan  
**And** `board.json` holds the same `project_id`, `epic_field_id` and `order_field_id` as the first part  

**Cleanup**:
```bash
git -C "$FACTORY_HOME/gate" worktree remove --force "$FACTORY_HOME/gate/merge" 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree prune
rm -f "$FACTORY_HOME/gate/state/.factory/board.json"
rm -rf "$FACTORY_HOME/gate/approve"
```

## Observed

Run `2026-11-02-11` on `factory-lab`: **PASS**, all three parts (`tests/uat/run/2026-11-02-11/summary.md`,
§3). Part 1: three `issue create` with `factory:story`, three `project item-add 3 --owner octocat`, two
`field-create` (`Epic`/TEXT, `Order`/NUMBER), six `item-edit`, no `--single-select-option-id`,
`board.json` with `project_number: 3` and three items, staging tree porcelain empty; the merge answered
first (`request.done` 16:50:13) and the first `project` call followed at 16:50:16, so the `loop` timer sent
the sync. Part 2: `issues 3 -> 3`, `items 3 -> 3`, `edits 6 -> 12`, same `issue`/`item_id` pairs. Part 3:
`issues 3 -> 4`, `items 3 -> 4`, the last issue is `3-7: The retry that keeps its place`, and the field ids
stay `FIELD_EPIC`/`FIELD_ORDER`. The runner was started in the guest's GUI iTerm session, because a
keychain read needs one in this VM; this case needs none itself. Evidence in
`tests/uat/run/2026-11-02-11/evidence/tc-3601-*`.

Run `2026-11-02-10`: Part 1 PASS; parts 2 and 3 were BLOCKED by a case defect (the new Plan PRs branched
from the pre-approval commit, so both merges answered `CF402`). The case now fetches and resets `work/po`
onto `origin/staging` before each new Plan PR.
