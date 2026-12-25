# TC-8.2-03: A moved head is refused, and the old record covers nothing

Proves Story 8.2 acceptance criterion 4 (`epics.md:2084-2085`, FR-40) on a real court: the PR head moves to
a commit the record does not cover, a merge asked at that head answers `CF401`, the PR stays open, the one
`split` record still covers only the old head, and a fresh record at the new head is what lets the merge land.

**Why the head must move with a plan change, not an empty commit.** AD-16's Plan merge takes two paths. A
change that stays inside one approved work unit merges on the Review Lead's `approve` verdict, with no
Decision Record, because `stay_refusal` returns `None` (`plan_change.py:30-53`, `_merge_inside` at
`execute_request_usecase.py:737-741`). An empty commit changes no plan path, so it takes that path and
merges: run `2026-11-29-06` showed exactly this, and an empty commit can never produce `CF401`. A commit
that adds a work unit makes `stay_refusal` return "it adds work unit …", the merge takes the Decision Record
path, and a record that does not cover the new head answers `CF401` (`_approval`,
`execute_request_usecase.py:1857-1868`).

**Why the merge request belongs here, not in TC-8.2-02.** `TC-8.2-02` ends at the record because its PR is
the first Plan PR of the court: against a `staging` that does not hold the unit yet, `stay_refusal` returns
"work unit … is not in the plan on `staging`", so the inside-unit path never applies and the merge would
need that record at that head. A merge there consumes the head, and a consumed head leaves criterion 4 with
nothing to move. The merge is asked in this case, after the head moves. The first answer held it on the
User's word, so the second answer here is the User's go at the new head: step 6 records it there, because no
record covers the new head, and the merge request follows at that head.

**Status**: NOT RUN — runnable on the VM after TC-8.2-02, in the same court

**Host / environment**: the court TC-8.2-02 left running: one `split` record at the PR head, the Plan PR open
into `staging`. The agent adds a work unit in the PO's own worktree and pushes it, asks for the merge at the
new head from the Delivery Manager's own pane, writes a fresh record at that head from the PO's own pane, and
asks again. The real `celestia` CLI, the private tmux server and the real GitHub App.

**Harness gate**: Control YES — the agent edits and commits the plan in the PO's worktree, pushes the plan
branch, and runs both calls from the Agents' own panes so each carries a bound caller. Observation YES — it
reads the two answers, the PR from `gh`, and the decisions log, and compares the record's `sha` with both
heads.

## Preconditions

- [ ] TC-8.2-02 PASSED in this run folder (verify:
  `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8202-checks.txt"` prints `1`)  
- [ ] The Plan PR is open and its head is the recorded `sha` (verify:
  `python3 -c 'import json,sys;pr=json.load(open(sys.argv[1]));rec=json.load(open(sys.argv[2]));print(pr["state"],pr["headRefOid"]==rec["sha"])' "$RUN_DIR/evidence/tc-8202-pr.json" "$RUN_DIR/evidence/tc-8202-decision.json"`
  prints `OPEN True`)  
- [ ] The PO's and the Delivery Manager's panes are registered (verify:
  `python3 -c 'import json,sys;a={s["agent_id"] for s in json.load(open(sys.argv[1]))["sessions"]};print({"po","delivery-manager"} <= a)' "$FACTORY_HOME/registry/sessions.json"`
  prints `True`)  

---

### TC-8.2-03: The merge at the moved head answers `CF401`, and a fresh record unblocks it

**Priority**: Critical
**Design Ref**: `epics.md:2084-2085` (Story 8.2 AC 4); `ARCHITECTURE-SPINE.md` AD-16 "Plan PR merge" steps 2
and 3; `01-project-structure/error-codes.md` `CF401`; `execute_request_usecase._approval` and `_merge_plan`;
`shared/domain/rules/plan_change.py` `stay_refusal`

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

# The PO's worktree is the one on the plan branch: find it by branch, never by a guessed path. A court keeps
# its Agent worktrees under `gate` (the state tree) or `work` (the Agent clones), so both are searched.
PO_WORKTREE="$(for root in "$FACTORY_HOME/gate" "$FACTORY_HOME/work"; do
  git -C "$root" worktree list --porcelain 2>/dev/null \
    | awk -v branch="refs/heads/$PLAN_BRANCH" '/^worktree /{path=$2} /^branch /{if ($2 == branch) print path}'
done | head -1)"
export PO_WORKTREE
test -n "$PO_WORKTREE"
test "$(git -C "$PO_WORKTREE" rev-parse HEAD)" = "$OLD_SHA"
```  
**When** the head moves with one added work unit, and the Delivery Manager asks for the merge at the new head  
```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT FACTORY_HOME STATE CELESTIA
export PR OLD_SHA UNIT PLAN_BRANCH PO_WORKTREE

# The commit adds a work unit. That is what makes `stay_refusal` return a reason, so the merge needs a
# Decision Record at the head: a change that stays inside the unit would merge on the verdict instead.
python3 - "$PO_WORKTREE/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
unit = [
    "  - id: spec-uat-second\n",
    "    flow: quick\n",
    "    path: .ai-aftifacts/specs/spec-uat-second\n",
    "    reason: A second unit, added by the case so the plan leaves the approved one.\n",
]
assert any(line.rstrip("\n") == "stories:" for line in lines), "the plan has no `stories:` key"
assert not any("spec-uat-second" in line for line in lines), "the case already added its unit"
index = next(i for i, line in enumerate(lines) if line.rstrip("\n") == "stories:")
path.write_text("".join(lines[:index] + unit + lines[index:]), encoding="utf-8")
print("added spec-uat-second before stories:")
PY

git -C "$PO_WORKTREE" add .ai-aftifacts/implementation-artifacts/factory-plan.yaml
git -C "$PO_WORKTREE" -c user.name=uat -c user.email=uat@example.com \
  commit -q -m "uat: add a second work unit so the plan leaves the approved one"
git -C "$PO_WORKTREE" --no-pager show --stat --oneline HEAD
zsh -lic "git -C $PO_WORKTREE -c credential.helper= -c credential.helper='!gh auth git-credential' push -q origin $PLAN_BRANCH"

zsh -lic "gh pr view $PR --json number,headRefOid,state" > "$RUN_DIR/evidence/tc-8203-pr.json"
NEW_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["headRefOid"])' \
  "$RUN_DIR/evidence/tc-8203-pr.json")"
export NEW_SHA
test "$NEW_SHA" != "$OLD_SHA"
printf 'old %s\nnew %s\n' "$OLD_SHA" "$NEW_SHA" > "$RUN_DIR/evidence/tc-8203-new-head.txt"

DM_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "delivery-manager"))' \
  "$FACTORY_HOME/registry/sessions.json")"
PO_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "po"))' \
  "$FACTORY_HOME/registry/sessions.json")"
export DM_PANE PO_PANE

# One script asks for a merge; the Agent's own pane runs it, so the request carries a bound caller.
cat > "$RUN_DIR/evidence/tc-8203-merge.sh" <<'SH'
#!/bin/sh
CELESTIA="$1"
PR="$2"
SHA="$3"
UNIT="$4"
ID="$5"
OUT="$6"
"$CELESTIA" request --request-id "$ID" --action merge --pr "$PR" --sha "$SHA" --work-unit "$UNIT" \
  | tee "$OUT"
SH
chmod +x "$RUN_DIR/evidence/tc-8203-merge.sh"

# A line typed during an Agent's turn queues; wait until it is `idle`, so the call runs now.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- python3 -c \
  'import json,sys; sys.exit(0 if any(s["agent_id"] == "delivery-manager" and s["status"] == "idle" for s in json.load(open(sys.argv[1]))["sessions"]) else 1)' \
  "$FACTORY_HOME/registry/sessions.json"

# -l sends the line literally; without it tmux reads the words as key names.
tmux -L celestia send-keys -l -t "$DM_PANE" \
  "!sh $RUN_DIR/evidence/tc-8203-merge.sh $CELESTIA $PR $NEW_SHA $UNIT uat:8.2:3a $RUN_DIR/evidence/tc-8203-refused.json"
tmux -L celestia send-keys -t "$DM_PANE" Enter

# Wait on the answer file the call writes, not on a guessed delay.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- test -s "$RUN_DIR/evidence/tc-8203-refused.json"

zsh -lic "gh pr view $PR --json number,headRefOid,state,url" \
  > "$RUN_DIR/evidence/tc-8203-pr-after.json"
cp "$STATE/.factory/decisions.jsonl" "$RUN_DIR/evidence/tc-8203-decisions.jsonl"

# The User's second answer at the new head, and the word that ends the hold the first answer set. The case
# types it in the PO's own pane rather than waiting for a live User turn, so the record and its `where` say
# that this one is scripted. No record covers the new head, so it takes a new `request_id`, as step 6 says.
cat > "$RUN_DIR/evidence/tc-8203-record.sh" <<'SH'
#!/bin/sh
CELESTIA="$1"
DECISION="$2"
PR="$3"
SHA="$4"
UNIT="$5"
ID="$6"
OUT="$7"
QUESTION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["question"])' "$DECISION")"
"$CELESTIA" decision record --request-id "$ID" --subject split --approves true --question "$QUESTION" \
  --user-words "Yes, merge the plan at this new head." \
  --where "uat:tc-8.2-03: the case types the second answer for the User" \
  --pr "$PR" --sha "$SHA" --work-unit "$UNIT" | tee "$OUT"
SH
chmod +x "$RUN_DIR/evidence/tc-8203-record.sh"

"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- python3 -c \
  'import json,sys; sys.exit(0 if any(s["agent_id"] == "po" and s["status"] == "idle" for s in json.load(open(sys.argv[1]))["sessions"]) else 1)' \
  "$FACTORY_HOME/registry/sessions.json"

tmux -L celestia send-keys -l -t "$PO_PANE" \
  "!sh $RUN_DIR/evidence/tc-8203-record.sh $CELESTIA $RUN_DIR/evidence/tc-8202-decision.json $PR $NEW_SHA $UNIT po:decision:$UNIT:$(printf '%s' "$NEW_SHA" | cut -c1-7) $RUN_DIR/evidence/tc-8203-record.json"
tmux -L celestia send-keys -t "$PO_PANE" Enter

"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- sh -c \
  "test \"\$(grep -c '\"subject\":\"split\"' '$STATE/.factory/decisions.jsonl')\" = 2"

# With a record at the new head, the same merge request at the same head lands.
tmux -L celestia send-keys -l -t "$DM_PANE" \
  "!sh $RUN_DIR/evidence/tc-8203-merge.sh $CELESTIA $PR $NEW_SHA $UNIT uat:8.2:3b $RUN_DIR/evidence/tc-8203-merged.json"
tmux -L celestia send-keys -t "$DM_PANE" Enter

"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- test -s "$RUN_DIR/evidence/tc-8203-merged.json"

zsh -lic "gh pr view $PR --json number,headRefOid,state,mergedAt,url" \
  > "$RUN_DIR/evidence/tc-8203-pr-merged.json"
cp "$STATE/.factory/decisions.jsonl" "$RUN_DIR/evidence/tc-8203-decisions-after.jsonl"

# One verdict per check, from the two answers, the PR and the decisions log.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8203-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
refused = json.loads((evidence / "tc-8203-refused.json").read_text(encoding="utf-8"))
second = json.loads((evidence / "tc-8203-merged.json").read_text(encoding="utf-8"))
after = json.loads((evidence / "tc-8203-pr-after.json").read_text(encoding="utf-8"))
merged = json.loads((evidence / "tc-8203-pr-merged.json").read_text(encoding="utf-8"))
heads = dict(
    line.split() for line in (evidence / "tc-8203-new-head.txt").read_text(encoding="utf-8").splitlines()
)


def splits(name: str) -> list[dict]:
    rows = [
        json.loads(line)
        for line in (evidence / name).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [row for row in rows if row.get("kind") == "decision.recorded" and row.get("subject") == "split"]


before = splits("tc-8203-decisions.jsonl")
every = splits("tc-8203-decisions-after.jsonl")
checks = {
    "cf401": refused.get("code") == "CF401",
    "still-open": after.get("state") == "OPEN",
    "old-record-not-reused": len(before) == 1
    and before[0].get("sha") == heads["old"]
    and heads["old"] != heads["new"],
    "fresh-record": len([row for row in every if row.get("sha") == heads["new"]]) == 1
    and len([row for row in every if row.get("sha") == heads["old"]]) == 1,
    "merged-after-answer": second.get("status") == "ok" and merged.get("state") == "MERGED",
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
```  
**Then** the merge at the moved head answers `CF401`, and the message names the PR and the head  
(verify: `tc-8203-checks.txt` prints `cf401 True`, and `tc-8203-refused.json` prints `CF401`)  
**And** the PR stays open at the new head, so nothing merged on the old record  
(verify: `tc-8203-checks.txt` prints `still-open True`, and `tc-8203-pr-after.json` prints the new `headRefOid`)  
**And** the one `split` record still covers the old head, so the answer must come again  
(verify: `tc-8203-checks.txt` prints `old-record-not-reused True`)  
**And** a fresh record at the new head is written, so each head holds one  
(verify: `tc-8203-checks.txt` prints `fresh-record True`, and `tc-8203-record.json` prints `CF000`)  
**And** the same merge request at that head then lands  
(verify: `tc-8203-checks.txt` prints `merged-after-answer True`, and `tc-8203-pr-merged.json` prints `MERGED`)  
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

The merge adds `approved_by:` for the unit the record names and nothing for `spec-uat-second`, so the added
unit lands unapproved and its Stories would refuse `CF413`; the case asserts the merge it drove, not that
unit. A court that runs this case does not carry the extra unit past the run: the product repo's `staging` is
the User's, and the case records it in `evidence/` for them to revert.
