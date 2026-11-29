# TC-8.3-02: The approved head already holds `SPEC.md`

Proves Story 8.3 acceptance criteria 2 and 4 (`epics.md:2099-2100`, `:2105-2106`, FR-42) on a real court:
after the User answers, the Plan PR's head holds every file the plan names, `SPEC.md` and `stories.yaml`
included, the `split` record's `sha` is that head, and no commit follows the head before the merge. A PO that
writes the spec after the plan moves the head past the answer; this case fails on that behaviour.

**Status**: NOT RUN — runnable on the VM after TC-8.3-01, in the same court

**Host / environment**: the court TC-8.3-01 left running: five sessions, the PO holding its question, the
real `celestia` CLI, the Factory's private tmux server, the real GitHub App. The answer is typed into the PO's
own pane, and the PO then writes, commits, pushes, opens the Plan PR and records the answer. No second
`start`.

**Why the answer withholds the merge.** Criterion 4 is that the merged commit is the approved head. A merge
here consumes the head, and this case reads the head at the record: the typed answer tells the PO to hold the
merge, and the `still-open` check proves it did. The refusal half of criterion 4 (a later commit needs a new
answer) is `test_execute_request_usecase.py::test_should_refuse_cf401_when_the_record_names_another_sha` and
TC-8.2-03; this case proves the half only a live court shows, that the approved head already carries the
spec.

**Harness gate**: Control YES — the agent types the answer into the PO's own pane. Observation YES — it reads
the PR head from `gh`, the tree at that commit from `git ls-tree`, and the record from
`.factory/decisions.jsonl`, then compares them.

## Preconditions

- [ ] TC-8.3-01 PASSED in this run folder, and its court still runs (verify:
  `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8301-checks.txt"` prints `1`)  
- [ ] The PO still holds its question and no `split` record exists (verify:
  `test ! -e "$STATE/.factory/decisions.jsonl"` exits 0)  
- [ ] The PO's pane is registered (verify:
  `python3 -c 'import json,sys;print([s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"]=="po"])' "$FACTORY_HOME/registry/sessions.json"`
  prints one pane id)  

---

### TC-8.3-02: The PR head at the record holds the spec

**Priority**: Critical
**Design Ref**: `epics.md:2099-2100`, `:2105-2106` (Story 8.3 AC 2 and 4, FR-42); `ARCHITECTURE-SPINE.md`
AD-16 "Plan PR merge" steps 2 and 3; `designs/06-data-modeling/README.md:54`; `skills/factory-po/SKILL.md`
`### The Plan PR` and `### The User's approval of the plan` step 3

**Given** the PO's unanswered court from TC-8.3-01  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export WORKTREE="$FACTORY_HOME/work/po"
mkdir -p "$RUN_DIR/evidence"

PO_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "po"))' \
  "$FACTORY_HOME/registry/sessions.json")"
export PO_PANE
test -f "$RUN_DIR/evidence/tc-8301-question.txt"
```  
**When** the User answers in the same pane, in plain words  
```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT STATE CELESTIA WORKTREE PO_PANE
cd "$PRODUCT_ROOT"

# `-l` sends the line literally. Without it tmux reads the words as key names and the pane receives
# nothing, which reads downstream as "the User never answered". The answer names every unit the question
# listed, because the skill plans a unit only when the answer names it. It withholds the merge so the head
# this case reads is the head the record covers.
tmux -L celestia send-keys -l -t "$PO_PANE" "Yes, go ahead with every unit and Story you named, and write the spec in the repo the way the question says. Do not ask the Delivery Manager to merge yet: I read the PR first."
tmux -L celestia send-keys -t "$PO_PANE" Enter

# Wait on the record the PO writes, not on a guessed delay: the PO must write the spec, commit, push, open
# the PR and then record, so this wait is the longest in the Story.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 10 -- \
  grep -q '"subject":"split"' "$STATE/.factory/decisions.jsonl"

zsh -lic "gh pr list --state all --limit 100 --json number,headRefName,state" \
  > "$RUN_DIR/evidence/tc-8302-prs.json"
PR="$(python3 -c 'import json,sys; print(next(p["number"] for p in json.load(open(sys.argv[1])) if p["headRefName"].startswith("plan/")))' \
  "$RUN_DIR/evidence/tc-8302-prs.json")"
export PR

zsh -lic "gh pr view $PR --json number,headRefOid,headRefName,baseRefName,url,state" \
  > "$RUN_DIR/evidence/tc-8302-pr.json"
HEAD_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["headRefOid"])' \
  "$RUN_DIR/evidence/tc-8302-pr.json")"
BRANCH="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["headRefName"])' \
  "$RUN_DIR/evidence/tc-8302-pr.json")"
export HEAD_SHA BRANCH

# The tree at the approved head, and the plan that head holds: the plan is the list of files the PR must
# already carry.
git -C "$WORKTREE" fetch origin >/dev/null 2>&1
git -C "$WORKTREE" ls-tree -r --name-only "$HEAD_SHA" \
  > "$RUN_DIR/evidence/tc-8302-tree.txt"
git -C "$WORKTREE" show "$HEAD_SHA:.ai-aftifacts/implementation-artifacts/factory-plan.yaml" \
  > "$RUN_DIR/evidence/tc-8302-plan.yaml"
git -C "$WORKTREE" rev-list "$HEAD_SHA..origin/$BRANCH" \
  > "$RUN_DIR/evidence/tc-8302-later.txt"

cp "$STATE/.factory/decisions.jsonl" "$RUN_DIR/evidence/tc-8302-decisions.jsonl"
python3 - "$RUN_DIR/evidence/tc-8302-decisions.jsonl" > "$RUN_DIR/evidence/tc-8302-decision.json" <<'PY'
import json, sys

records = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
splits = [
    record
    for record in records
    if record.get("kind") == "decision.recorded" and record.get("subject") == "split"
]
json.dump(splits[0] if splits else {}, sys.stdout, indent=2)
print()
PY

# One verdict per check, from the PR, the tree at its head, the plan at its head and the record.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8302-checks.txt" <<'PY'
import json, re, sys
from pathlib import Path

evidence = Path(sys.argv[1])
pr = json.loads((evidence / "tc-8302-pr.json").read_text(encoding="utf-8"))
record = json.loads((evidence / "tc-8302-decision.json").read_text(encoding="utf-8"))
tree = {
    line.strip()
    for line in (evidence / "tc-8302-tree.txt").read_text(encoding="utf-8").splitlines()
    if line.strip()
}
plan = (evidence / "tc-8302-plan.yaml").read_text(encoding="utf-8")
later = [
    line.strip()
    for line in (evidence / "tc-8302-later.txt").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
paths = [value.strip('"') for value in re.findall(r"^\s+path:\s*(\S+)\s*$", plan, re.M)]
specs = [path for path in paths if path.endswith("/SPEC.md")]
stories = [f"{path.rsplit('/', 1)[0]}/stories.yaml" for path in specs]
checks = {
    "spec-at-head": bool(paths) and all(path in tree for path in paths) and bool(specs)
    and all(path in tree for path in stories),
    "record-at-head": record.get("sha") == pr["headRefOid"],
    "no-later-commit": later == [],
    "still-open": pr["state"] == "OPEN",
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
```  
**Then** the Plan PR head holds every file the plan names, `SPEC.md` and `stories.yaml` included  
(verify: `tc-8302-checks.txt` prints `spec-at-head True`, and `tc-8302-tree.txt` lists each `path` from
`tc-8302-plan.yaml`)  
**And** the `split` record's `sha` is that head, so the approved head is the recorded head  
(verify: `tc-8302-checks.txt` prints `record-at-head True`)  
**And** no commit follows the head, so no spec-only commit moves it after the answer  
(verify: `tc-8302-checks.txt` prints `no-later-commit True`, and `tc-8302-later.txt` is empty)  
**And** the PR is still open at that head, because this case asks for no merge  
(verify: `tc-8302-checks.txt` prints `still-open True`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8302-checks.txt"` prints `1`)  

**Cleanup**: none. The open PR and its record are TC-8.3-03's background; that case's cleanup stops the
Factory, removes the state worktree and leaves the PR for the User to merge or close.
