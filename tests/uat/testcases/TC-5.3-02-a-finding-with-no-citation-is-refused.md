# TC-5.3-02: A finding with no citation is refused

Proves Story 5.3 acceptance criterion 2 (`epics.md:1523`, FR-9): given a finding whose `cites` is blank, the
call answers `invalid CF101` naming that finding and posts nothing.

A `cites` of `""` fails the request schema before the runner's rule runs, so this case uses one space. The
space passes the schema's `minLength: 1` and reaches the rule, which refuses it as blank.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds the GitHub stand-in's check runs and the three moves before the verdict. No
real GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.3-02: `CF101` names finding 1, and nothing reaches GitHub or the file

**Priority**: Critical
**Design Ref**: `01-project-structure/error-codes.md` `CF101`; `shared/domain/rules/review_verdict.py`
`citation_refusal`; `03-ingress-api/rpc/agent.review.verdict.md` Errors; FR-9, AD-21

**Given** a harness home with green checks and one passing Scenario at the PR SHA, and the Story at
`validating` on that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5302-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5302-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
python3 - "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, sys
path, sha = sys.argv[1], sys.argv[2]
state = json.load(open(path, encoding="utf-8"))
state["checks"] = {sha: [
    {"name": "factory-quality", "status": "completed", "conclusion": "success",
     "app": {"slug": "celestia-factory"}},
]}
json.dump(state, open(path, "w", encoding="utf-8"), indent=2)
PY
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000540", "time": "2026-11-04T09:00:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
cat > "$FACTORY/runs/4-2/holdouts.jsonl" <<JSON
{"id": "0199a6f0-0530-7000-8000-000000000541", "time": "2026-11-04T09:03:00Z", "agent": "lab-1-validator", "kind": "holdout.result", "request_id": "seed:4-2:holdout:HS-07", "target": "story", "scenario_id": "HS-07", "sha": "$PR_SHA", "result": "pass", "story_id": "4-2"}
JSON
for path in runs/4-2/state.jsonl runs/4-2/holdouts.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5302-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5302-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5302-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5302-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5302-session.txt"` prints `1`  

**When** the Review Lead sends back one finding whose `cites` is one space  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
celestia review verdict <<'JSON' > "$RUN_DIR/evidence/tc-5302-verdict.json" 2>&1
{"request_id": "review-lead:verdict:42:nocite", "story_id": "4-2", "pr": 42, "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "verdict": "send-back", "summary": "Send back: 1 finding.", "findings": [{"path": "src/auth/lock.py", "line": 18, "severity": "blocking", "cites": " ", "text": "The lock never ends."}]}
JSON
cat "$RUN_DIR/evidence/tc-5302-verdict.json"
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-5302-gh-calls.jsonl"
python3 - "$RUN_DIR/evidence/tc-5302-verdict.json" "$RUN_DIR/evidence/tc-5302-gh-calls.jsonl" \
  "$FACTORY/reviews/42/$PR_SHA.json" > "$RUN_DIR/evidence/tc-5302-facts.txt" <<'PY'
import json, os, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
rows = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8")]
writes = [r for r in rows if "reviews" in " ".join(r["argv"]) or r["argv"][:2] == ["issue", "comment"]]
print("answer", answer["status"], answer["code"])
print("message", answer["message"])
print("github writes", len(writes))
print("file exists", os.path.exists(sys.argv[3]))
PY
cat "$RUN_DIR/evidence/tc-5302-facts.txt"
```  
**Then** the answer is `invalid` with `CF101` — verify: `grep -c '^answer invalid CF101$' "$RUN_DIR/evidence/tc-5302-facts.txt"` prints `1`  
**And** the message names finding 1 and the citation it must give — verify: `grep -c '^message cites: finding 1 names no citation; cite a Blueprint section, a Story criterion or a failed holdout id$' "$RUN_DIR/evidence/tc-5302-facts.txt"` prints `1`  
**And** no review and no PR comment reached GitHub — verify: `grep -c '^github writes 0$' "$RUN_DIR/evidence/tc-5302-facts.txt"` prints `1`  
**And** no verdict file exists — verify: `grep -c '^file exists False$' "$RUN_DIR/evidence/tc-5302-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
