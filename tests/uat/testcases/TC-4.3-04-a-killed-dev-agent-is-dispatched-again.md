# TC-4.3-04: A killed Dev Agent session is dispatched again within one loop, with a new session id

Proves Story 4.3 acceptance criteria 5 and 6 (`epics.md:1285-1286`): a `claimed` or `building` Story whose
Dev Agent session is gone is dispatched again by `ReconcileRunsUseCase` on the loop, and the new session
has a new session id because one Story gets one fresh session per dispatch (AD-1).

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`), 10/10 checks.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, and the sleeping `claude` stand-in TC-4.3-01 writes. The loop runs every 60 s. No real
GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.3-04: a dead Dev Agent session comes back with a new session id

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 (one session per Story, a new one per dispatch), AD-2 (fixed
`lab-<n>-dev` id); `01-project-structure/modules.md:155` (`ReconcileRunsUseCase`); `epics.md` Story 4.3;
FR-4, FR-7

**Given** a fresh harness home with the plan of TC-4.3-01, its runner serving, and Story `4-2` claimed and  
then moved to `building` by its Dev Agent, so its session runs  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4304-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4304-harness.txt"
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
SCRATCH=/tmp/cfuat-37/scratch-4304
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
    depends_on: ["4-1"]
    touches: ["src/story/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Create and close named Labs\nstatus: done\n---\n' > "$PLAN/spec-4-1-create-labs.md"
printf -- '---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n' > "$PLAN/spec-4-2-claim.md"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4304-session.txt" 2>&1
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4304-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl" <<'PY'
import json, sys
path = sys.argv[1]
rows = [json.loads(line) for line in open(path, encoding="utf-8")]
last = dict(rows[-1])
last["id"] = "0199a6f0-0300-7000-8000-000000000301"
last["request_id"] = "lab-1-dev:run:4-2:building"
last["agent"] = "lab-1-dev"
last["from"], last["to"] = "claimed", "building"
last.pop("sha", None)
rows.append(last)
open(path, "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
print("seeded building")
PY
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["session_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4304-first-session-id.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4304-first-session-id.txt"
# One tick with a healthy Dev Agent: its id stays and nothing ends it.
sleep 6
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["session_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4304-healthy-session-id.txt" 2>&1
grep -c '"kind":"session.ended"' \
  "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl" \
  > "$RUN_DIR/evidence/tc-4304-healthy-ends.txt" 2>&1 || true
cat "$RUN_DIR/evidence/tc-4304-healthy-session-id.txt" "$RUN_DIR/evidence/tc-4304-healthy-ends.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4304-harness.txt"` prints `3`  
**And** the first Dev Agent session is registered with a session id — verify: `grep -cE '^[0-9a-f-]{36}$' "$RUN_DIR/evidence/tc-4304-first-session-id.txt"` prints `1`  
**And** a tick leaves the healthy Dev Agent alone, its id unchanged and no `session.ended` written — verify: `test "$(cat "$RUN_DIR/evidence/tc-4304-first-session-id.txt")" = "$(cat "$RUN_DIR/evidence/tc-4304-healthy-session-id.txt")"; echo $?` prints `0` and `grep -c '^0$' "$RUN_DIR/evidence/tc-4304-healthy-ends.txt"` prints `1`  

**When** the Dev Agent's window is killed and the loop runs  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
WIN=$(tmux -L celestia list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
  | awk -F'|' -v p="$FACTORY_HOME_PHYSICAL/work/lab-1/story-4-2" '$2 == p {print $1}')
if [ -z "$WIN" ]; then echo "dev-window-missing" >&2; exit 1; fi
tmux -L celestia kill-window -t "factory:$WIN"
for _ in $(seq 1 40); do
  NOW=$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); s=[x for x in d["sessions"] if x["agent_id"]=="lab-1-dev"]; print(s[0]["session_id"] if s else "none")' \
    "$FACTORY_HOME/registry/sessions.json")
  test "$NOW" != "$(cat "$RUN_DIR/evidence/tc-4304-first-session-id.txt")" && break
  sleep 5
done
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print([s["session_id"] for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-4304-second-session-id.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4304-second-session-id.txt"
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4304-windows.txt" 2>&1
cat "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/sessions.jsonl" \
  > "$RUN_DIR/evidence/tc-4304-session-records.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-4304-windows.txt"
```  
**Then** a window runs again in the Story's worktree — verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-2$' "$RUN_DIR/evidence/tc-4304-windows.txt"` prints `1`  
**And** the runner registered the new session as `lab-1-dev` — verify: `grep -c '"agent_id": "lab-1-dev"' "$FACTORY_HOME/registry/sessions.json"` prints `1`  
**And** the new session id differs from the killed one — verify: `test "$(cat "$RUN_DIR/evidence/tc-4304-first-session-id.txt")" != "$(cat "$RUN_DIR/evidence/tc-4304-second-session-id.txt")"; echo $?` prints `0`  
**And** the runner recorded one end and two starts for `lab-1-dev` — verify: `grep -c '"kind":"session.ended"' "$RUN_DIR/evidence/tc-4304-session-records.jsonl"` prints `1` and `grep -c '"kind":"session.started"' "$RUN_DIR/evidence/tc-4304-session-records.jsonl"` prints `2`  
**And** the Story's run stayed `building`, so the Dev Agent's boot move was not undone — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; print(rows[-1]["to"])' "$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl"` prints `building`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4304
```
