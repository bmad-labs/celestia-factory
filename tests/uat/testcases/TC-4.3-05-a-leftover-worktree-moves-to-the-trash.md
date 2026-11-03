# TC-4.3-05: A leftover worktree moves to `work/.trash/` and the lane starts clean

Proves Story 4.3 acceptance criterion 2 (`epics.md:1276`): a Story worktree left behind on another branch,
with uncommitted work in it, moves to `work/.trash/<time>/story-<id>/` and is never deleted, its commits
kept on a local `trash/<time>-story-<id>` branch; a fresh worktree is created on the Story's own branch.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`), 10/10 checks.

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

### TC-4.3-05: the leftover worktree keeps its work under `.trash`, and the new one is clean

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-8 (a worktree per Story, the work is never deleted),
`04-egress-api/git.md:43` (`worktree prune`); `designs/README.md` D3 (the trash name); `epics.md` Story
4.3; FR-4

**Given** a fresh harness home with the plan of TC-4.3-01, its runner serving, and a `work/lab-1/story-4-2/`  
worktree left on `main` with an uncommitted file  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4305-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4305-harness.txt"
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
SCRATCH=/tmp/cfuat-37/scratch-4305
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
mkdir -p "$FACTORY_HOME/work/lab-1"
git -C "$FACTORY_HOME/work" worktree add --quiet -b story-tmp-4305 "$FACTORY_HOME/work/lab-1/story-4-2" origin/staging
printf 'half done\n' > "$FACTORY_HOME/work/lab-1/story-4-2/half-done.txt"
git -C "$FACTORY_HOME/work/lab-1/story-4-2" rev-parse --abbrev-ref HEAD \
  > "$RUN_DIR/evidence/tc-4305-leftover-branch.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4305-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4305-leftover-branch.txt"
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4305-harness.txt"` prints `3`  
**And** the leftover worktree is on another branch — verify: `grep -c '^story-tmp-4305$' "$RUN_DIR/evidence/tc-4305-leftover-branch.txt"` prints `1`  

**When** the DM claims Story `4-2` for `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4305-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4305-claim.json"
find "$FACTORY_HOME/work/.trash" -maxdepth 3 -type d > "$RUN_DIR/evidence/tc-4305-trash.txt" 2>&1
find "$FACTORY_HOME/work/.trash" -name 'half-done.txt' > "$RUN_DIR/evidence/tc-4305-kept.txt" 2>&1
TRASHED=$(find "$FACTORY_HOME/work/.trash" -maxdepth 2 -type d -name story-4-2 | head -1)
BRANCH="trash/$(basename "$(dirname "$TRASHED")")-$(basename "$TRASHED")"
printf '%s\n' "$BRANCH" > "$RUN_DIR/evidence/tc-4305-trash-branch.txt"
git -C "$FACTORY_HOME/work" rev-parse "$BRANCH" > "$RUN_DIR/evidence/tc-4305-trash-sha.txt" 2>&1
git -C "$FACTORY_HOME/work" rev-parse story-tmp-4305 > "$RUN_DIR/evidence/tc-4305-old-sha.txt" 2>&1
test ! -e "$TRASHED/.git"; echo "plain-folder-exit=$?" > "$RUN_DIR/evidence/tc-4305-plain.txt"
git -C "$FACTORY_HOME/work/lab-1/story-4-2" status --porcelain \
  > "$RUN_DIR/evidence/tc-4305-clean.txt" 2>&1
git -C "$FACTORY_HOME/work/lab-1/story-4-2" rev-parse --abbrev-ref HEAD \
  > "$RUN_DIR/evidence/tc-4305-branch.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4305-trash.txt" "$RUN_DIR/evidence/tc-4305-branch.txt"
```  
**Then** the claim answered `ok` with `to: claimed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4305-claim.json"` prints `ok claimed`  
**And** the leftover worktree sits under `work/.trash/<time>/story-4-2/` — verify: `grep -cE '^'"$FACTORY_HOME"'/work/\.trash/[0-9]{8}T[0-9]{6}Z/story-4-2$' "$RUN_DIR/evidence/tc-4305-trash.txt"` prints `1`  
**And** its uncommitted file is still there, so no work was deleted — verify: `grep -cE '/\.trash/[0-9]{8}T[0-9]{6}Z/story-4-2/half-done\.txt$' "$RUN_DIR/evidence/tc-4305-kept.txt"` prints `1`  
**And** the trash is a plain folder, so the Story's branch is free for the fresh worktree — verify: `grep -c '^plain-folder-exit=0$' "$RUN_DIR/evidence/tc-4305-plain.txt"` prints `1`  
**And** its history sits on a local `trash/<time>-story-4-2` branch at the leftover's HEAD — verify: `grep -cE '^trash/[0-9]{8}T[0-9]{6}Z-story-4-2$' "$RUN_DIR/evidence/tc-4305-trash-branch.txt"` prints `1` and `test "$(cat "$RUN_DIR/evidence/tc-4305-trash-sha.txt")" = "$(cat "$RUN_DIR/evidence/tc-4305-old-sha.txt")"; echo $?` prints `0`  
**And** the new worktree is on `story/4-2-claim-the-next-ready-story` with a clean tree — verify: `grep -c '^story/4-2-claim-the-next-ready-story$' "$RUN_DIR/evidence/tc-4305-branch.txt"` prints `1` and `test ! -s "$RUN_DIR/evidence/tc-4305-clean.txt"; echo $?` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4305
```
