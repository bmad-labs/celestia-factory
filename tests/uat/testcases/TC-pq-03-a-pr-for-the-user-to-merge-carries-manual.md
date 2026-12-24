# TC-pq-03: A PR for the User to merge carries Manual

Proves the spec's rows "PR for the User to merge" and "PR has `Manual` already" (`spec-pr-questions-on-the-pr.md`, FR-12):
within one loop the runner adds `Manual` to an open Setup, Blueprint or Proposal PR of the Factory, keeps the grade label, and
writes nothing on the next loop. A Story PR, and a PR the User opened, get no label.

**Status**: PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-02/`)

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its
scratch home `/tmp/cfuat-37/home`. `fake-gh.py` keeps the PR's comments, labels and assignees in `$UAT_GH_STATE`.

**Harness gate**: Control YES: the open PRs are seeded in the stand-in GitHub and the real runner's own loop acts.
Observation YES: the labels and the call log are read from the stand-in, not from the runner.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-pq-03: Manual on the User's PRs only, once

**Priority**: High
**Design Ref**: `shared/domain/rules/github_writes.py` `needs_manual_label`; `04-egress-api/github.md` "The `Manual` label"; FR-12, AD-7

**Given** a harness home and five open PRs, and the Setup PR 61 is graded `silver` already  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-pq03-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 - "$UAT_GH_STATE" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr_labels"] = {"61": ["silver"]}
state["pulls"] = [
    {"number": 61, "headRefName": "setup/ci-workflow", "baseRefName": "main"},
    {"number": 62, "headRefName": "blueprint/locked-accounts", "baseRefName": "main"},
    {"number": 63, "headRefName": "proposal/2026-12-24", "baseRefName": "main"},
    {"number": 64, "headRefName": "story/5-8-silver", "baseRefName": "staging"},
    {"number": 65, "headRefName": "setup/my-own", "baseRefName": "main", "author": {"login": "octocat"}},
]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
```  
**When** the runner's loop runs  
```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 150 5 -- grep -q '"63", "--add-label", "Manual"' "$UAT_GH_LOG"
python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))["pr_labels"], sort_keys=True))' "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-pq03-labels.txt"
cat "$RUN_DIR/evidence/tc-pq03-labels.txt"
```  
**Then** the three PRs for the User hold `Manual`, PR 61 keeps `silver`, and PRs 64 and 65 hold no label (verify: `cat "$RUN_DIR/evidence/tc-pq03-labels.txt"` prints `{"61": ["silver", "Manual"], "62": ["Manual"], "63": ["Manual"]}`)  

**When** two more loops list the open PRs  
```bash
LISTS=$(grep -c '"--limit", "100"' "$UAT_GH_LOG")
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 200 5 -- sh -c 'test "$(grep -c "\"--limit\", \"100\"" "$1")" -ge "$2"' _ "$UAT_GH_LOG" "$((LISTS + 2))"
echo "lists $LISTS then $(grep -c '"--limit", "100"' "$UAT_GH_LOG")" > "$RUN_DIR/evidence/tc-pq03-lists.txt"
grep -c '"--add-label", "Manual"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-pq03-writes.txt"
cat "$RUN_DIR/evidence/tc-pq03-lists.txt" "$RUN_DIR/evidence/tc-pq03-writes.txt"
```  
**Then** no PR got a second write (verify: `cat "$RUN_DIR/evidence/tc-pq03-writes.txt"` prints `3`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
