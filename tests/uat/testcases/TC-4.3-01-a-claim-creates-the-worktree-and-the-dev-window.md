# TC-4.3-01: A claim creates the Story worktree and starts `lab-1-dev` in it

Proves Story 4.3 acceptance criterion 1 (`epics.md:1273-1275`): the Delivery Manager claims a ready Story
and the runner creates `work/lab-1/story-4-2/` on branch `story/4-2-claim-the-next-ready-story` from the
claim's recorded `sha`, then starts the Dev Agent's session (`lab-1-dev`) with that folder as its working
directory; the tmux window takes the Agent's display name, so the folder it runs in and the registry entry
prove the launch.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`), 8/8 checks.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` (its `README.md` names every file), a scratch home
`/tmp/cfuat-37/home` served by the real `runner_app.py`. The harness lays out a local bare `origin`, the
gate clone with its `merge/` worktree, a `gh` stand-in and a `claude` stand-in. A `claude` stand-in that
exits at once makes a launch refuse `CF999`, so this case replaces the pinned `claude` with a stand-in that
answers `--version` and `agents --json` from the harness's own script and then sleeps. No real GitHub,
keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `runtime/settings/dev.json` exists in the checkout (verify: `test -f "$PROJECT_ROOT/runtime/settings/dev.json"; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.3-01: one claim, one worktree at the claim's SHA, one Dev Agent window

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-8 (`lab-<n>/story-<id>/`), AD-1 (one Dev Agent session per
Story), AD-7 (`story/<id>-<slug>`); `designs/README.md:60,163`; `02-factory-records/run.state-changed.md`
(`sha`); `01-project-structure/modules.md:155-156`; `epics.md` Story 4.3; FR-4, FR-7, FR-30

**Given** a fresh harness home, its runner serving the socket, a committed `epic-4-context.md` on `staging`,  
a plan whose Story `4-2` is ready, and a `claude` stand-in whose pane stays alive  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4301-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4301-harness.txt"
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
print("stand-in written:", path)
PY
. "$HARNESS/env.sh"
# The epic context is a committed file of the product; the worktree checks it out and the runner touches it.
SCRATCH=/tmp/cfuat-37/scratch-4301
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 4 context\n' > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "epic 4 context"
git -C "$SCRATCH" push --quiet origin HEAD:staging
git -C "$FACTORY_HOME/gate" fetch --quiet origin
mkdir -p "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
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
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-4301-staging-sha.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4301-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4301-session.txt"
```  
**Then** the harness printed `socket_exit=0`, `deployed_exit=0` and `cursor_exit=0` — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4301-harness.txt"` prints `3`  
**And** the committed epic context is on `origin/staging` — verify: `git --git-dir "$UAT_ORIGIN" ls-tree --name-only staging .ai-aftifacts/implementation-artifacts/ | grep -c epic-4-context.md` prints `1`  
**And** the Delivery Manager shell is registered as a session — verify: `grep -c 'registered delivery-manager delivery-manager Domain Keeper' "$RUN_DIR/evidence/tc-4301-session.txt"` prints `1`  

**When** the DM claims Story `4-2` for `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4301-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4301-claim.json"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
test -d "$WORKTREE"
echo "worktree-exit=$?" > "$RUN_DIR/evidence/tc-4301-facts.txt"
git -C "$WORKTREE" rev-parse --abbrev-ref HEAD >> "$RUN_DIR/evidence/tc-4301-facts.txt" 2>&1
git -C "$WORKTREE" rev-parse HEAD >> "$RUN_DIR/evidence/tc-4301-facts.txt" 2>&1
tmux -L celestia list-windows -t factory -F '#{window_name}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4301-windows.txt" 2>&1
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4301-sessions.json"
cp "$FACTORY_HOME/gate/state/.factory/worktrees.json" "$RUN_DIR/evidence/tc-4301-worktrees.json" 2>&1
cat "$RUN_DIR/evidence/tc-4301-facts.txt" "$RUN_DIR/evidence/tc-4301-windows.txt"
```  
**Then** the claim answered `ok` with `to: claimed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4301-claim.json"` prints `ok claimed`  
**And** `work/lab-1/story-4-2/` exists on `story/4-2-claim-the-next-ready-story` at the claim's `sha` — verify: `head -3 "$RUN_DIR/evidence/tc-4301-facts.txt" | paste -sd' ' - | grep -c '^worktree-exit=0 story/4-2-claim-the-next-ready-story '"$(cat "$RUN_DIR/evidence/tc-4301-staging-sha.txt")"'$'` prints `1`  
**And** the Dev Agent's window runs with that folder as its working directory — verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-2$' "$RUN_DIR/evidence/tc-4301-windows.txt"` prints `1`  
**And** the session the runner registered for that window is `lab-1-dev` — verify: `grep -c '"agent_id": "lab-1-dev"' "$RUN_DIR/evidence/tc-4301-sessions.json"` prints `1`  
**And** `worktrees.json` holds the Story's entry with its Lab, Story and branch — verify: `python3 -c 'import json,sys; e=[w for w in json.load(open(sys.argv[1]))["worktrees"] if w["kind"]=="story"][0]; print(e["story_id"], e["lab_id"], e["owner"], e["branch"])' "$RUN_DIR/evidence/tc-4301-worktrees.json"` prints `4-2 lab-1 lab-1-dev story/4-2-claim-the-next-ready-story`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4301
```
