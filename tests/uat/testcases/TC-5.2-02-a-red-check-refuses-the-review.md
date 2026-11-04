# TC-5.2-02: A red check refuses the review

Proves Story 5.2 acceptance criterion 1's refusal (`epics.md:1496-1500`): given a Story PR whose SHA
carries `factory-quality` `failure`, the Review Lead's `celestia run set` with `to: reviewing` answers
`refused CF304` naming that check, and `runs/<id>/state.jsonl` gains no record.

**Status**: NOT RUN — material corrected after run 2026-11-05-09; rerun pending

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case seeds the three moves before the review and replaces the harness's `gh` shim with
one that answers `commits/<sha>/check-runs` from a file. No real GitHub, keychain, product repo or Claude
Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.2-02: `CF304` names the failing check and writes nothing

**Priority**: Critical
**Design Ref**: `01-project-structure/error-codes.md:28` (`CF304`); `shared/domain/rules/review_packet.py`
`review_refusal`; `shared/domain/rules/lesson_evidence.py` `all_checks_passed`; AD-18; AD-21

**Given** a harness home with a merged plan, a red `factory-quality` check, and the Story at `validating`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5202-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5202-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-1
    unit: epic-4
    title: Create and close named Labs
    kind: feature
    depends_on: []
    touches: ["src/labs/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 4-2
    unit: epic-4
    title: Claim the next ready Story
    kind: feature
    depends_on: ["4-1"]
    touches: ["src/story/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Create and close named Labs\nstatus: done\n---\n' > "$SPECS/spec-4-1-create-labs.md"
printf -- '---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-4-2-claim.md"
cat > "$RUN_DIR/evidence/tc-5202-checks.json" <<'JSON'
{"check_runs": [
  {"name": "factory-quality", "status": "completed", "conclusion": "failure",
   "app": {"slug": "celestia-factory"}},
  {"name": "factory-quality/tests", "status": "completed", "conclusion": "success",
   "app": {"slug": "celestia-factory"}}
]}
JSON
cat > /tmp/cfuat-37/bin/gh <<SH
#!/bin/sh
case "\$*" in
  *"/check-runs"*) cat "$RUN_DIR/evidence/tc-5202-checks.json" ;;
  *) exec python3 "$HARNESS/fake-gh.py" "\$@" ;;
esac
SH
chmod +x /tmp/cfuat-37/bin/gh
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<JSON
{"id": "0199a6f0-0520-7000-8000-000000000530", "time": "2026-11-04T09:00:00Z", "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "seed:4-2:claimed", "story_id": "4-2", "from": null, "to": "claimed", "lab_id": "lab-1", "sha": "$(git --git-dir "$UAT_ORIGIN" rev-parse staging)", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0520-7000-8000-000000000531", "time": "2026-11-04T09:01:00Z", "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "seed:4-2:building", "story_id": "4-2", "from": "claimed", "to": "building", "lab_loop": 0, "review_cycle": 0}
{"id": "0199a6f0-0520-7000-8000-000000000532", "time": "2026-11-04T09:02:00Z", "agent": "lab-1-validator", "kind": "run.state-changed", "request_id": "seed:4-2:validating", "story_id": "4-2", "from": "building", "to": "validating", "lab_id": "lab-1", "sha": "$PR_SHA", "lab_loop": 0, "review_cycle": 0}
JSON
for path in runs/4-2/state.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead "Aether" \
  > "$RUN_DIR/evidence/tc-5202-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5202-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5202-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5202-harness.txt"` prints `1`  
**And** the Review Lead shell is registered as a session — verify: `grep -c 'registered review-lead review-lead Aether' "$RUN_DIR/evidence/tc-5202-session.txt"` prints `1`  

**When** the Review Lead moves the run to `reviewing` at that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl"
wc -l < "$STATE" | tr -d '[:space:]' > "$RUN_DIR/evidence/tc-5202-before.txt"
celestia run set <<JSON > "$RUN_DIR/evidence/tc-5202-reviewing.json" 2>&1
{"request_id": "review-lead:run:4-2:reviewing", "story_id": "4-2", "to": "reviewing", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"}
JSON
cat "$RUN_DIR/evidence/tc-5202-reviewing.json"
wc -l < "$STATE" | tr -d '[:space:]' > "$RUN_DIR/evidence/tc-5202-after.txt"
cat "$RUN_DIR/evidence/tc-5202-before.txt" "$RUN_DIR/evidence/tc-5202-after.txt"
```  
**Then** the answer is `refused` with `CF304` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"])' "$RUN_DIR/evidence/tc-5202-reviewing.json"` prints `refused CF304`  
**And** the message names the failing check and the SHA — verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["message"])' "$RUN_DIR/evidence/tc-5202-reviewing.json"` prints `factory-quality is not green at \`3f9a1c2\`: factory-quality: failure`  
**And** `runs/4-2/state.jsonl` gained no record — verify: `paste "$RUN_DIR/evidence/tc-5202-before.txt" "$RUN_DIR/evidence/tc-5202-after.txt"` prints `3	3`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
