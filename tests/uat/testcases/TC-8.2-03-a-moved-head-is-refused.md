# TC-8.2-03: A moved head is refused, and the old record covers nothing

Proves Story 8.2 acceptance criterion 4 (`epics.md:2084-2085`, FR-40) on a real court: after the PR head
moves past the recorded commit, a merge asked at the new head answers `CF401`, the PR stays open, and the one
`split` record still covers only the old head. The answer must come again at the new head.

The case asks at the **new** head, the head the record does not cover, so it takes `CF401`'s path. A merge
asked at the recorded SHA instead answers `CF101`, because the PR is not there; the skills map both codes,
and this case does not drive the `CF101` one.

**Status**: NOT RUN — runnable on the VM after TC-8.2-02, in the same court

**Host / environment**: the court TC-8.2-02 left running: one `split` record at the PR head, the Plan PR open
into `staging`. The agent moves the head with one empty commit in the PO's own worktree and pushes it, then
asks for the merge from the Delivery Manager's own pane, so the request carries a bound caller. The real
`celestia` CLI, the private tmux server and the real GitHub App.

**Harness gate**: Control YES — the agent commits and pushes to the plan branch and types the merge request
into the Delivery Manager's pane. Observation YES — it reads the refusal, the PR from `gh`, and the decisions
log, and compares the record's `sha` with both heads.

## Preconditions

- [ ] TC-8.2-02 PASSED in this run folder (verify:
  `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8202-checks.txt"` prints `1`)  
- [ ] The Plan PR is open and its head is the recorded `sha` (verify:
  `python3 -c 'import json,sys;pr=json.load(open(sys.argv[1]));rec=json.load(open(sys.argv[2]));print(pr["state"],pr["headRefOid"]==rec["sha"])' "$RUN_DIR/evidence/tc-8202-pr.json" "$RUN_DIR/evidence/tc-8202-decision.json"`
  prints `OPEN True`)  
- [ ] The Delivery Manager's pane is registered (verify:
  `python3 -c 'import json,sys;print([s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"]=="delivery-manager"])' "$FACTORY_HOME/registry/sessions.json"`
  prints one pane id)  

---

### TC-8.2-03: The merge at the moved head answers `CF401`

**Priority**: Critical
**Design Ref**: `epics.md:2084-2085` (Story 8.2 AC 4); `ARCHITECTURE-SPINE.md` AD-16 "Plan PR merge" steps 2
and 3; `01-project-structure/error-codes.md` `CF401`; `execute_request_usecase._approval`

**Given** the approved Plan PR from TC-8.2-02, and its head about to move  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"

PR="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["number"])' \
  "$RUN_DIR/evidence/tc-8202-pr.json")"
OLD_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' \
  "$RUN_DIR/evidence/tc-8202-decision.json")"
UNIT="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["work_unit"])' \
  "$RUN_DIR/evidence/tc-8202-decision.json")"
PLAN_BRANCH="$(python3 -c 'import json,sys; print(next(p["headRefName"] for p in json.load(open(sys.argv[1])) if p["number"] == int(sys.argv[2])))' \
  "$RUN_DIR/evidence/tc-8202-prs.json" "$PR")"
export PR OLD_SHA UNIT PLAN_BRANCH

# The PO's worktree is the one on the plan branch: find it by branch, never by a guessed path.
PO_WORKTREE="$(git -C "$FACTORY_HOME/gate" worktree list --porcelain \
  | awk -v branch="refs/heads/$PLAN_BRANCH" '/^worktree /{path=$2} /^branch /{if ($2 == branch) print path}')"
export PO_WORKTREE
test -n "$PO_WORKTREE"
test "$(git -C "$PO_WORKTREE" rev-parse HEAD)" = "$OLD_SHA"
```  
**When** the head moves with one empty commit, and the Delivery Manager asks for the merge at the new head  
```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT FACTORY_HOME STATE CELESTIA
export PR OLD_SHA UNIT PLAN_BRANCH PO_WORKTREE

# The commit changes the plan in no way: it only moves the head past the recorded SHA.
git -C "$PO_WORKTREE" -c user.name=uat -c user.email=uat@example.com \
  commit -q --allow-empty -m "uat: move the plan head"
zsh -lic "git -C $PO_WORKTREE -c credential.helper= -c credential.helper='!gh auth git-credential' push -q origin $PLAN_BRANCH"

zsh -lic "gh pr view $PR --json number,headRefOid,state" > "$RUN_DIR/evidence/tc-8203-pr.json"
NEW_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["headRefOid"])' \
  "$RUN_DIR/evidence/tc-8203-pr.json")"
export NEW_SHA
test "$NEW_SHA" != "$OLD_SHA"
printf 'old %s\nnew %s\n' "$OLD_SHA" "$NEW_SHA" > "$RUN_DIR/evidence/tc-8203-new-head.txt"

DM_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "delivery-manager"))' \
  "$FACTORY_HOME/registry/sessions.json")"
export DM_PANE

# A line typed during the Delivery Manager's turn queues; wait until it is `idle`, so the call runs now.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- python3 -c \
  'import json,sys; sys.exit(0 if any(s["agent_id"] == "delivery-manager" and s["status"] == "idle" for s in json.load(open(sys.argv[1]))["sessions"]) else 1)' \
  "$FACTORY_HOME/registry/sessions.json"

# The Delivery Manager's own shell runs this, so the request carries a bound caller.
cat > "$RUN_DIR/evidence/tc-8203-merge.sh" <<'SH'
#!/bin/sh
CELESTIA="$1"
PR="$2"
SHA="$3"
UNIT="$4"
OUT="$5"
"$CELESTIA" request --request-id uat:8.2:3 --action merge --pr "$PR" --sha "$SHA" --work-unit "$UNIT" \
  | tee "$OUT"
SH
chmod +x "$RUN_DIR/evidence/tc-8203-merge.sh"
tmux -L celestia send-keys -l -t "$DM_PANE" \
  "!sh $RUN_DIR/evidence/tc-8203-merge.sh $CELESTIA $PR $NEW_SHA $UNIT $RUN_DIR/evidence/tc-8203-refused.json"
tmux -L celestia send-keys -t "$DM_PANE" Enter

# Wait on the answer file the call writes, not on a guessed delay.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- test -s "$RUN_DIR/evidence/tc-8203-refused.json"

zsh -lic "gh pr view $PR --json number,headRefOid,state,url" \
  > "$RUN_DIR/evidence/tc-8203-pr-after.json"
cp "$STATE/.factory/decisions.jsonl" "$RUN_DIR/evidence/tc-8203-decisions.jsonl"

# One verdict per check, from the answer, the PR and the decisions log.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8203-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
answer = json.loads((evidence / "tc-8203-refused.json").read_text(encoding="utf-8"))
after = json.loads((evidence / "tc-8203-pr-after.json").read_text(encoding="utf-8"))
heads = dict(
    line.split() for line in (evidence / "tc-8203-new-head.txt").read_text(encoding="utf-8").splitlines()
)
records = [
    json.loads(line)
    for line in (evidence / "tc-8203-decisions.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
splits = [
    row
    for row in records
    if row.get("kind") == "decision.recorded" and row.get("subject") == "split"
]
checks = {
    "cf401": answer.get("code") == "CF401",
    "still-open": after.get("state") == "OPEN",
    "old-record-not-reused": len(splits) == 1
    and splits[0].get("sha") == heads["old"]
    and splits[0].get("sha") != heads["new"],
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
```  
**Then** the answer is `CF401`, and its message names the PR and the head  
(verify: `tc-8203-checks.txt` prints `cf401 True`, and `tc-8203-refused.json` prints `CF401`)  
**And** the PR stays open at the new head, so nothing merged  
(verify: `tc-8203-checks.txt` prints `still-open True`, and `tc-8203-pr-after.json` prints the new `headRefOid`)  
**And** the one `split` record still covers the old head, so the answer must come again  
(verify: `tc-8203-checks.txt` prints `old-record-not-reused True`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8203-checks.txt"` prints `1`)  

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
```

The Plan PR stays open for the User: the run merges nothing, and a real re-ask needs the User's words.
