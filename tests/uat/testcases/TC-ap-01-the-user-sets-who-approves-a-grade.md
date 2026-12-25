# TC-ap-01: The User sets who approves a grade

Proves the spec's rows "Key changes to `factory`", "Key changes to `user`" and "`silver_approver = "factory"`"
(`spec-agents-finish-prs-2-approver-per-grade.md`, FR-33): the runner reads the key again without a restart.

**Status**: PASS 2026-12-25 (VM, run `tests/uat/run/2026-12-25-03/`)

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its
scratch home `/tmp/cfuat-37/home`. `always_review = ["src/auth/**"]` makes a change of `src/auth/login.py` Silver.

**Harness gate**: Control YES: the case calls the real `celestia request` against the real runner and edits the real
`factory.toml`. Observation YES: the result is read from the stand-in GitHub state and the record files.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-ap-01: a changed key ends the question, and the User can take the approval back

**Priority**: Critical
**Design Ref**: `01-project-structure/configuration.md` `silver_approver`; FR-33, AD-16

**Given** a Silver PR with an open question to the User  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-ap01-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" > "$RUN_DIR/evidence/tc-ap01-session.txt" 2>&1
SHA=$("$HARNESS/seed-silver.sh" auth 'LOCKED = True')
echo "$SHA" > "$RUN_DIR/evidence/tc-ap01-sha.txt"
celestia request > "$RUN_DIR/evidence/tc-ap01-grade.json" 2>&1 <<JSON
{"request_id": "delivery-manager:request:grade:51:$(echo "$SHA" | cut -c1-12)", "action": "grade", "story_id": "5-8", "pr": 51, "sha": "$SHA"}
JSON
grep -c 'question=true' "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-ap01-asked.txt"
```  
**When** the User sets `silver_approver = "factory"`  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
sed -i '' 's/^silver_approver = "user"/silver_approver = "factory"/' "$FACTORY_HOME/config/factory.toml"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- grep -q 'the settings need no approval' "$FACTORY_HOME/gate/state/.factory/escalations.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" "$RUN_DIR/evidence/tc-ap01-escalations.jsonl"
cat "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/tc-ap01-inbox.jsonl"
```  
**Then** the grade says that the PR waits, and the PR held one question (verify: `grep -c 'it waits for the approval of the User' "$RUN_DIR/evidence/tc-ap01-grade.json"` prints `1`, and `cat "$RUN_DIR/evidence/tc-ap01-asked.txt"` prints `1`)  
**And** the question closed, and the Delivery Manager has one notice (verify: `grep -c 'the settings need no approval' "$RUN_DIR/evidence/tc-ap01-escalations.jsonl"` and `grep -c 'ask for its merge' "$RUN_DIR/evidence/tc-ap01-inbox.jsonl"` each print `1`)  

**When** the User sets the key back to `"user"`, and the Delivery Manager asks for the merge, then for the grade  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
sed -i '' 's/^silver_approver = "factory"/silver_approver = "user"/' "$FACTORY_HOME/config/factory.toml"
SHA=$(cat "$RUN_DIR/evidence/tc-ap01-sha.txt"); SHORT=$(echo "$SHA" | cut -c1-12)
ask() {
  celestia request <<JSON
{"request_id": "delivery-manager:request:$1:51:$SHORT$2", "action": "$1", "story_id": "5-8", "pr": 51, "sha": "$SHA"}
JSON
}
ask merge "" > "$RUN_DIR/evidence/tc-ap01-merge.json" 2>&1
ask grade ":ask:1" > "$RUN_DIR/evidence/tc-ap01-grade-2.json" 2>&1
grep -c '"escalation.opened"' "$FACTORY_HOME/gate/state/.factory/escalations.jsonl" > "$RUN_DIR/evidence/tc-ap01-opened.txt"
```  
**Then** the merge is refused, and the question is open again (verify: `grep -c 'CF401' "$RUN_DIR/evidence/tc-ap01-merge.json"` prints `1`, `grep -c 'it waits for the approval of the User' "$RUN_DIR/evidence/tc-ap01-grade-2.json"` prints `1`, and `cat "$RUN_DIR/evidence/tc-ap01-opened.txt"` prints `2`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
