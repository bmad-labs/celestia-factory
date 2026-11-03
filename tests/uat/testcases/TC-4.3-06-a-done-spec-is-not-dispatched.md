# TC-4.3-06: A Story whose spec is `done` is never dispatched

Proves Story 4.3 acceptance criterion 6 (`epics.md:1288-1289`): a `done` spec is never re-dispatched,
because a second build of it would be a paid follow-up review (AD-6). The claim record stands; no worktree,
no window and no `worktrees.json` entry appear.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`), 7/7 checks.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, and the sleeping `claude` stand-in TC-4.3-01 writes. No real GitHub, keychain, product
repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.3-06: a `done` spec gets no worktree and no window

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 ("The Factory never re-dispatches a `done` spec");
`01-project-structure/modules.md:156` (`DispatchStoryUseCase`); `epics.md` Story 4.3; FR-30

**Given** a fresh harness home with the plan of TC-4.3-01, its runner serving, and Story `4-2`'s spec at  
`status: 'done'` in the plan tree  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4306-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4306-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
  agents) exec python3 "{harness}/claude-stand-in.py" "$@" ;;
esac
exec sleep 3600
''')
path.chmod(0o755)
PY
. "$HARNESS/env.sh"
SCRATCH=/tmp/cfuat-37/scratch-4306
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 4 context\n' > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "context"
git -C "$SCRATCH" push --quiet origin HEAD:staging
git -C "$FACTORY_HOME/gate" fetch --quiet origin
git -C "$FACTORY_HOME/gate/merge" reset --quiet --hard origin/staging
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
cat > "$PLAN/factory-plan.yaml" <<'YAML'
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
    depends_on: []
    touches: ["src/story/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Claim the next ready Story\nstatus: '"'"'done'"'"'\n---\n' > "$PLAN/spec-4-2-claim.md"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4306-session.txt" 2>&1
grep '^status' "$PLAN/spec-4-2-claim.md" > "$RUN_DIR/evidence/tc-4306-spec-status.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4306-spec-status.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4306-harness.txt"` prints `3`  
**And** the plan's spec for Story `4-2` is `done` — verify: `grep -c "done" "$RUN_DIR/evidence/tc-4306-spec-status.txt"` prints `1`  

**When** the DM claims Story `4-2` for `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4306-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4306-claim.json"
sleep 5
test -d "$FACTORY_HOME/work/lab-1/story-4-2"
echo "worktree-exit=$?" > "$RUN_DIR/evidence/tc-4306-facts.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  >> "$RUN_DIR/evidence/tc-4306-facts.txt" 2>&1
python3 - "$FACTORY_HOME/gate/state/.factory/worktrees.json" >> "$RUN_DIR/evidence/tc-4306-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
doc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"worktrees": []}
print("story-entries", sum(1 for w in doc.get("worktrees", []) if w.get("story_id") == "4-2"))
PY
cat "$RUN_DIR/evidence/tc-4306-facts.txt"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["agent_id"] for s in d["sessions"]])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4306-agents.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4306-agents.txt"
```  
**Then** the claim answered `ok` with `to: claimed`, so the claim record stands — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4306-claim.json"` prints `ok claimed`  
**And** no Story worktree exists — verify: `grep -c '^worktree-exit=1$' "$RUN_DIR/evidence/tc-4306-facts.txt"` prints `1`  
**And** no window runs in the Story's folder — verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-2$' "$RUN_DIR/evidence/tc-4306-facts.txt"` prints `0`  
**And** no `lab-1-dev` session is registered — verify: `grep -c 'lab-1-dev' "$RUN_DIR/evidence/tc-4306-agents.txt"` prints `0`  
**And** `worktrees.json` holds no entry for the Story, because no launch happened — verify: `grep -c '^story-entries 0$' "$RUN_DIR/evidence/tc-4306-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4306
```
