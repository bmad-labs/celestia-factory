# TC-8.2-02: One `split` record at the approved head

Proves Story 8.2 acceptance criterion 2 (`epics.md:2077-2079`, FR-40) on a real court: the User answers the
PO's question in plain words, and exactly one `decision.recorded` with `subject: split` lands with the User's
own `user_words`, the `work_unit`, the Plan PR number and the PR's own head SHA; the copy is a comment on
that PR, and its `copy_url` names it.

**Status**: NOT RUN — runnable on the VM after TC-8.2-01, in the same court

**Host / environment**: the court TC-8.2-01 left running: five sessions, the PO holding its question, the
real `celestia` CLI, the Factory's private tmux server, the real GitHub App. The answer is typed into the PO's
own pane, and the PO then writes, pushes, opens the Plan PR and records the answer. No second `start`.

**Why the merge request belongs to TC-8.2-03.** This case ends at the record. Its PR is the first Plan PR of
the court, so it adds the work unit and cannot take the inside-unit path of AD-16 (`stay_refusal` returns "it
adds work unit …" against a `staging` that does not hold it yet); the merge would need this record at this
head, and once it lands the head is gone under the record. Criterion 4 then has nothing to move: a merge at
the recorded SHA answers `CF401` only while a head exists that the record does not cover. So the merge is
asked in `TC-8.2-03`, after that case moves the head. The typed answer tells the PO to hold the merge for the
same reason, and the `still-open` check proves it did. That answer is the `not yet` path of `### The User's
approval of the plan` step 6: the PO records it, sends no merge request, and waits for the User's word.

**Harness gate**: Control YES — the agent types the answer into the PO's own pane. Observation YES — it reads
the record file, the PR from `gh` and the PR's comments, and compares the record's `sha` with the PR's
`headRefOid`.

## Preconditions

- [ ] TC-8.2-01 PASSED in this run folder, and its court still runs (verify:
  `"$FACTORY_HOME/bin/celestia" status` starts `Running.`)  
- [ ] The PO still holds its question and no `split` record exists (verify:
  `! grep -q '"subject":"split"' "$STATE/.factory/decisions.jsonl"` exits 0, or the file is absent)  
- [ ] The PO's pane is registered (verify:
  `python3 -c 'import json,sys;print([s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"]=="po"])' "$FACTORY_HOME/registry/sessions.json"`
  prints one pane id)  

---

### TC-8.2-02: The answer becomes one record at the PR head

**Priority**: Critical
**Design Ref**: `epics.md:2077-2079` (Story 8.2 AC 2); `ARCHITECTURE-SPINE.md` AD-14, AD-16; FR-18;
`designs/02-factory-records/P_DECISION.schema.json`; `designs/06-data-modeling/decision.schema.json`

**Given** the PO's unanswered court from TC-8.2-01  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"

PO_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "po"))' \
  "$FACTORY_HOME/registry/sessions.json")"
export PO_PANE
test -f "$RUN_DIR/evidence/tc-8201-question.txt"
```  
**When** the User answers in the same pane, in plain words  
```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT STATE CELESTIA PO_PANE
cd "$PRODUCT_ROOT"

# `-l` sends the line literally. Without it tmux reads the words as key names and the pane receives
# nothing, which reads downstream as "the User never answered". The answer names the units the question
# listed, because the skill plans a unit only when the answer names it. It also withholds the merge: those
# words are the `not yet` step 6 honors, and the head must stay moveable for TC-8.2-03, where a merge would
# take the record's own head away.
tmux -L celestia send-keys -l -t "$PO_PANE" "Yes, go ahead with every unit and Story you named. Do not ask the Delivery Manager to merge: I read the PR first, and the merge is my call in the next case."
tmux -L celestia send-keys -t "$PO_PANE" Enter

# Wait on the record the PO writes, not on a guessed delay: the PO must commit, push, open the PR and then
# record, so this wait is the longest in the Story.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 10 -- \
  grep -q '"subject":"split"' "$STATE/.factory/decisions.jsonl"

zsh -lic "gh pr list --state all --limit 100 --json number,headRefName,state" \
  > "$RUN_DIR/evidence/tc-8202-prs.json"
PR="$(python3 -c 'import json,sys; print(next(p["number"] for p in json.load(open(sys.argv[1])) if p["headRefName"].startswith("plan/")))' \
  "$RUN_DIR/evidence/tc-8202-prs.json")"
export PR

zsh -lic "gh pr view $PR --json number,headRefOid,baseRefName,url,state" \
  > "$RUN_DIR/evidence/tc-8202-pr.json"
zsh -lic "gh pr view $PR --json comments" > "$RUN_DIR/evidence/tc-8202-copy.json"

cp "$STATE/.factory/decisions.jsonl" "$RUN_DIR/evidence/tc-8202-decisions.jsonl"
python3 - "$RUN_DIR/evidence/tc-8202-decisions.jsonl" > "$RUN_DIR/evidence/tc-8202-decision.json" <<'PY'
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

# One verdict per check, from the record, the PR and the PR's comments.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8202-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
pr = json.loads((evidence / "tc-8202-pr.json").read_text(encoding="utf-8"))
record = json.loads((evidence / "tc-8202-decision.json").read_text(encoding="utf-8"))
comments = json.loads((evidence / "tc-8202-copy.json").read_text(encoding="utf-8"))["comments"]
records = [
    json.loads(line)
    for line in (evidence / "tc-8202-decisions.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
splits = [
    row
    for row in records
    if row.get("kind") == "decision.recorded" and row.get("subject") == "split"
]
copy_url = record.get("copy_url", "")
checks = {
    "one-record": len(splits) == 1,
    "sha-is-head": record.get("sha") == pr["headRefOid"],
    "still-open": pr["state"] == "OPEN",
    "copy-names-pr": f"/pull/{pr['number']}" in copy_url
    and any(comment.get("url") == copy_url for comment in comments),
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
```  
**Then** exactly one `split` record exists  
(verify: `tc-8202-checks.txt` prints `one-record True`)  
**And** its `sha` is the PR's `headRefOid`, so the record covers the head the merge will read  
(verify: `tc-8202-checks.txt` prints `sha-is-head True`, and `tc-8202-decision.json` prints `subject`, `pr`,
`sha` and `work_unit`)  
**And** its `user_words` is the User's answer, in the User's words  
(verify: `grep -c "Yes, go ahead with every unit and Story you named. Do not ask the Delivery Manager to merge: I read the PR first, and the merge is my call in the next case." "$RUN_DIR/evidence/tc-8202-decision.json"` prints `1`)  
**And** its `copy_url` is a comment on that PR  
(verify: `tc-8202-checks.txt` prints `copy-names-pr True`)  
**And** the PR is still open at the recorded head, because the answer told the PO to wait and it sent no
merge request (`### The User's approval of the plan` step 6)  
(verify: `tc-8202-checks.txt` prints `still-open True`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8202-checks.txt"` prints `1`)  

**Cleanup**: none. The record and the open PR are TC-8.2-03's precondition in this run folder, so the court
keeps running and nothing is reverted. TC-8.2-03's cleanup stops the Factory, removes the state worktree and
leaves the PR for the User.
