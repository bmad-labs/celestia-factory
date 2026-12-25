# TC-3.6-02: a board the App may not write falls back to the PAT, else a health problem

Proves Story 3.6 acceptance criterion 4: when the App cannot write a user-owned board (`HTTP 403`), the
runner does the board writes with the Projects-only PAT from the keychain item
`celestia.<repo>.board-pat`; when there is none, it records the health problem `board:sync` with GitHub's
message, and no BMAD file changes either way.

**Status**: PASS (run `2026-11-02-11`). The scratch keychain item was added, read and deleted again from
the guest's GUI iTerm session; a non-GUI SSH session cannot do either. Run `2026-11-02-10` recorded that
refusal (`tests/uat/run/2026-11-02-10/evidence/tc-3602-keychain-add.txt`):

```
$ security add-generic-password -s celestia.acme-uat36.board-pat -a octocat -w uat-board-pat -U
security: SecKeychainItemCreateFromContent (<default>): User interaction is not allowed.
exit=36
```

`launchctl asuser 501 security …` answers `Could not switch to audit session 0x186a3: 1: Operation not
permitted`. Run `2026-11-02-11` did it through the guest's own iTerm window with cua-driver
(`tests/uat/run/2026-11-02-11/evidence/tc-3602-keychain-gui.png`), and started the runner in that window
too, because the board PAT goes through the same `security` call.

**Host / environment**: the TC-3.6-01 harness, repo `acme/uat36` on `/tmp/cfuat-36`, which supplies
`user_github_login = "octocat"`, `board_project_number = 3`, the runner's `gate/merge` worktree and the
stand-in `gh`. This case changes two things in it:

- the stand-in refuses every `project` call with exit `1` and stderr
  `HTTP 403: Resource not accessible by integration` while `GH_TOKEN` is not `uat-board-pat`, and
  answers it when `GH_TOKEN` is `uat-board-pat`;
- the keychain item the runner reads is a scratch item in the guest only:
  `celestia.acme-uat36.board-pat`, account `octocat`, holding `uat-board-pat`.

The runner reads the keychain lazily on the refusal, so deleting the item needs no restart. In this VM a
keychain read needs a process in the GUI session: start the runner from the guest's iTerm window, not over
SSH. The sync
itself arrives on `publishing`'s next `loop` tick, up to 60 s after the merge plus its paced
writes, so each part waits with a 180 s budget.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)  
- [ ] The stand-in `gh` refuses `project` calls for the App token and accepts them for `uat-board-pat`  
- [ ] The scratch keychain item exists in the guest's GUI session: `security add-generic-password -s celestia.acme-uat36.board-pat -a octocat -w uat-board-pat -U` run in the guest's iTerm window, and the runner started from that window  
- [ ] The item answers `uat-board-pat` (verify: `security find-generic-password -s celestia.acme-uat36.board-pat -a octocat -w` prints `uat-board-pat`)  
- [ ] No board cache (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/board.json" && echo fresh` prints `fresh`)  
- [ ] No open `board:sync` problem (verify: `python3 -c 'import json,os,sys; p=sys.argv[1]; d=json.load(open(p)) if os.path.exists(p) else {"problems": []}; print([x["key"] for x in d["problems"]])' "$FACTORY_HOME/registry/health.json"` prints `[]`)  

---

### TC-3.6-02: the PAT does the board writes the App is refused

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-14 "Progress Board"; `designs/04-egress-api/github.md` board rows and the `HTTP 403` row; `designs/04-egress-api/macos-host.md` "Keychain" Board PAT row; FR-6; `epics.md` Story 3.6

**Given** the scratch keychain item, a `gh` stand-in that refuses the App on every board call, and a plan with Stories `3-5` and `3-6` on `plan/epic-3`  
**When** the DM merges Plan PR 61  
```bash
. "$RUN_DIR/env.sh"
cd "$FACTORY_HOME/work/po"
cat > .ai-aftifacts/implementation-artifacts/factory-plan.yaml <<'YAML'
version: 1
work_units:
  - id: epic-3
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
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
YAML
cat > .ai-aftifacts/planning-artifacts/epics.md <<'MD'
# Epic List

### Epic 3: Hand over a Blueprint, get an approved plan on GitHub

### Story 3.5: Read-back, Plan PR and the User's approval

As the User,
I want the plan read back to me before it merges.

### Story 3.6: The plan on the GitHub Progress Board

As the User,
I want every Epic and Story to show on my board.
MD
git add .ai-aftifacts
git -c user.name=uat -c user.email=uat@example.com commit -q -m "plan/epic-3: the Epic 3 plan"
git push -q origin plan/epic-3
git rev-parse HEAD > "$RUN_DIR/evidence/tc-3602-head.txt"
HEAD=$(cat "$RUN_DIR/evidence/tc-3602-head.txt")
python3 - "$UAT_GH_STATE" "$HEAD" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 61, "url": "https://github.com/acme/uat36/pull/61", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("stand-in PR 61 at", sys.argv[2])
PY
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-3602-decision.json"
{"request_id": "po:decision:plan-61", "subject": "split", "approves": true, "question": "Approve the Epic 3 plan?", "user_words": "yes", "where": "https://github.com/acme/uat36/pull/61", "pr": 61, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3602-decision.json"
```
The next block is a new shell, registered as the Delivery Manager: the PO's own shell cannot ask for the
merge (`CF201`).
```bash
. "$RUN_DIR/env.sh"
HEAD=$(cat "$RUN_DIR/evidence/tc-3602-head.txt")
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3602-merge.json"
{"request_id": "delivery-manager:request:merge:61:$HEAD", "action": "merge", "pr": 61, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3602-merge.json"
# The sync arrives on the next `loop` tick: up to 60 s, plus the paced writes; 180 s is the budget.
for _ in $(seq 1 36); do
  test -e "$FACTORY_HOME/gate/state/.factory/board.json" && break
  sleep 5
done
cat "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-3602-requests.jsonl"
grep '"project"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3602-board-calls.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/board.json" "$RUN_DIR/evidence/tc-3602-board.json"
cat "$RUN_DIR/evidence/tc-3602-board.json"
python3 - "$UAT_GH_LOG" <<'PY'
import json, sys
calls = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
project = [call for call in calls if call["argv"][:1] == ["project"]]
outside = [call for call in calls if call["argv"][:1] != ["project"] and call["token"] == "uat-board-pat"]
first_attempts = project[0::2]
retries = project[1::2]
print("project-calls:", len(project), "board-pat-outside-board:", len(outside))
for call in project:
    print(call["token"], " ".join(call["argv"]))
assert first_attempts and len(first_attempts) == len(retries), "every project call must be retried once"
assert all(call["token"] != "uat-board-pat" for call in first_attempts), "a first attempt used the board PAT"
assert all(call["token"] == "uat-board-pat" for call in retries), "a retry did not use the board PAT"
assert not outside, "a non-board command carried the board PAT"
print("every project call: App token, then uat-board-pat")
PY
python3 - "$FACTORY_HOME/registry/health.json" <<'PY'
import json, os, sys
document = json.load(open(sys.argv[1], encoding="utf-8")) if os.path.exists(sys.argv[1]) else {"problems": []}
print("health:", [problem["key"] for problem in document["problems"]])
assert not any(problem["key"] == "board:sync" for problem in document["problems"])
PY
```  
**Then** every `project` call in `$UAT_GH_LOG` appears twice, once with the App token and then once with `uat-board-pat`  
**And** no command outside the board rows carries `uat-board-pat`  
**And** the second call is the one that answered, so `board.json` exists and holds two `items[]` entries, one per Story, and every `project item-add 3` names `--owner octocat`  
**And** `requests.jsonl` holds one `request.done` and no `request.refused`  
**And** `registry/health.json` holds no `board:sync` problem  

### TC-3.6-02 (second part): without the PAT the sync records GitHub's message

**Priority**: Critical

**Given** the same board, with the scratch keychain item deleted and a second Plan PR 62 on `plan/epic-3b`, built from the merged `staging`, waiting  
**When** the DM merges Plan PR 62  
```bash
. "$RUN_DIR/env.sh"
BEFORE_ITEMS=$(grep -c '"project", "item-add"' "$UAT_GH_LOG")
printf '%s\n' "$BEFORE_ITEMS" > "$RUN_DIR/evidence/tc-3602-items-before.txt"
security delete-generic-password -s celestia.acme-uat36.board-pat -a octocat >/dev/null 2>&1 || true
cd "$FACTORY_HOME/work/po"
# The first merge put `approved_by` on `staging`; a Plan PR must branch from it, or the merge answers CF402.
git fetch -q origin
git reset --hard -q origin/staging
git checkout -q -b plan/epic-3b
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
git -c user.name=uat -c user.email=uat@example.com commit -q -m "plan/epic-3b: add Story 3-7"
git push -q origin plan/epic-3b
git rev-parse HEAD > "$RUN_DIR/evidence/tc-3602-head-2.txt"
HEAD2=$(cat "$RUN_DIR/evidence/tc-3602-head-2.txt")
python3 - "$UAT_GH_STATE" "$HEAD2" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 62, "url": "https://github.com/acme/uat36/pull/62", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3b", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("stand-in PR 62 at", sys.argv[2])
PY
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-3602-decision-62.json"
{"request_id": "po:decision:plan-62", "subject": "split", "approves": true, "question": "Approve the Epic 3 plan?", "user_words": "yes", "where": "https://github.com/acme/uat36/pull/62", "pr": 62, "sha": "$HEAD2", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3602-decision-62.json"
```
The next block is a new shell, registered as the Delivery Manager.
```bash
. "$RUN_DIR/env.sh"
HEAD2=$(cat "$RUN_DIR/evidence/tc-3602-head-2.txt")
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3602-merge-2.json"
{"request_id": "delivery-manager:request:merge:62:$HEAD2", "action": "merge", "pr": 62, "sha": "$HEAD2", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3602-merge-2.json"
# The sync arrives on the next `loop` tick, inside 60 s plus the paced writes, and records the
# problem; 180 s is the budget.
for _ in $(seq 1 36); do
  grep -q '"key": "board:sync"' "$FACTORY_HOME/registry/health.json" 2>/dev/null && break
  sleep 5
done
cat "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-3602-requests-2.jsonl"
cat "$FACTORY_HOME/registry/health.json" > "$RUN_DIR/evidence/tc-3602-health.json"
cat "$RUN_DIR/evidence/tc-3602-health.json"
python3 - "$FACTORY_HOME/registry/health.json" <<'PY'
import json, sys
problems = [problem for problem in json.load(open(sys.argv[1], encoding="utf-8"))["problems"] if problem["key"] == "board:sync"]
print("board:sync problems:", len(problems))
assert len(problems) == 1
assert "Resource not accessible by integration" in problems[0]["message"], problems[0]["message"]
print("message:", problems[0]["message"])
PY
```
The next block is a new shell, not a registered session: `celestia status` is the User's command and a
registered Agent's shell is refused `CF201`.
```bash
. "$RUN_DIR/env.sh"
celestia status > "$RUN_DIR/evidence/tc-3602-status.txt" 2>&1
celestia status --json > "$RUN_DIR/evidence/tc-3602-status.json" 2>&1
cat "$RUN_DIR/evidence/tc-3602-status.txt"
python3 - "$RUN_DIR/evidence/tc-3602-status.json" <<'PY'
import json, sys
status = json.load(open(sys.argv[1], encoding="utf-8"))
problems = status["data"]["health_problems"]
print("status health_problems:", problems)
assert any("Resource not accessible by integration" in problem for problem in problems), problems
PY
BEFORE_ITEMS=$(cat "$RUN_DIR/evidence/tc-3602-items-before.txt")
AFTER_ITEMS=$(grep -c '"project", "item-add"' "$UAT_GH_LOG")
printf 'items: %s -> %s\n' "$BEFORE_ITEMS" "$AFTER_ITEMS" > "$RUN_DIR/evidence/tc-3602-item-count.txt"
cat "$RUN_DIR/evidence/tc-3602-item-count.txt"
git -C "$FACTORY_HOME/gate/merge" status --porcelain > "$RUN_DIR/evidence/tc-3602-tree.txt"
cat "$RUN_DIR/evidence/tc-3602-tree.txt"
```  
**Then** `registry/health.json` holds one problem whose key is `board:sync`  
**And** its message carries `Resource not accessible by integration`  
**And** `celestia status --json` carries that same message in `health_problems`, which is a list of messages, not keys; no health-problem count is asserted, because the case's own registered shells also open `claude-agents`  
**And** the merge still answers `accepted`, `requests.jsonl` holds its `request.done`, and no `request.refused` is written  
**And** the item count did not grow, so no board item was added  
**And** `git -C "$FACTORY_HOME/gate/merge" status --porcelain` prints nothing  

**Cleanup**:
```bash
security delete-generic-password -s celestia.acme-uat36.board-pat -a octocat >/dev/null 2>&1 || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$FACTORY_HOME/gate/merge" 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree prune
rm -f "$FACTORY_HOME/gate/state/.factory/board.json"
rm -rf "$FACTORY_HOME/gate/approve"
```

## Observed

Run `2026-11-02-11` on `factory-lab`: **PASS**, both parts (`tests/uat/run/2026-11-02-11/summary.md`, §4).
Part 1: all 10 board calls appear twice, `uat-token-1` then `uat-board-pat`; `board-pat-outside-board: 0`;
`board.json` holds two items with `project_number: 3`; `health: []`; one `request.submitted`, one
`request.done`, no `request.refused`. Part 2: one `board:sync` problem with
`gh project: HTTP 403: Resource not accessible by integration`, carried in `celestia status --json`;
`items: 4 -> 4`; staging tree porcelain empty.

**The keychain needs a GUI-session process in this VM.** The item was added and read in the guest's own
iTerm window (`evidence/tc-3602-keychain-gui.png`), while an SSH session reading the same item exits `36`
(`evidence/tc-3602-keychain-ssh-read.txt`). The runner has to be started from that window too: the board
PAT goes through the same `security find-generic-password` call. Deleted after the run
(`evidence/tc-3602-keychain-deleted.png`, `find-generic-password` exits `44`).

Run `2026-11-02-10`: BLOCKED. The guest keychain refused the scratch item (`User interaction is not
allowed.`, exit 36), so Part 1 never ran, and part 2's merge answered `CF402`. The case now resets
`work/po` onto `origin/staging` before the new Plan PR.
