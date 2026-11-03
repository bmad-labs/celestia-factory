# TC-4.4-05: The Story holds the plan before the first code change, and that commit has both trailers

Proves Story 4.4 acceptance criterion 4, first half (`epics.md:1304-1305`, NFR-6): the Dev Agent writes its
understanding and its plan under `## Implementation Notes` in the Story spec, commits that text before it
changes code, and the commit carries `Factory-Agent` and `Factory-Role`.

**Status**: BLOCKED — needs one real `bmad-build-auto` run on the pinned Claude Code 2.1.308, at the
provider's cost. No agent may spend that turn; the User runs this case.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and the **real** pinned `claude`.
The check reads the Dev worktree's own history, so nothing outside the scratch home is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The pinned Claude Code is installed on the VM (verify: `test -x ~/.celestia/tools/claude/2.1.308/claude; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.4-05: the notes commit precedes the first code commit and carries both trailers

**Priority**: Critical
**Design Ref**: `skills/factory-dev/SKILL.md` `## Before you code`, `## Commit trailers`;
`ARCHITECTURE-SPINE.md` AD-6 (commit trailers); `epics.md` Story 4.4; NFR-6

**Given** a fresh harness home, its runner serving, a committed `epic-4-context.md`, a Story spec at  
`ready-for-dev`, and the real pinned Claude Code on the harness `PATH`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4405-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4405-harness.txt"
. "$HARNESS/env.sh"
cp ~/.celestia/tools/claude/2.1.308/claude /tmp/cfuat-37/tools/claude/2.1.308/claude
SCRATCH=/tmp/cfuat-37/scratch-4405
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts" "$SCRATCH/.ai-aftifacts/planning-artifacts"
printf '# Epic 4 Context: the Story pipeline\n' > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
cat > "$SCRATCH/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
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
printf -- '---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n\n## Acceptance Criteria\n\nOne claim.\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md"
printf '# Epics\n\n### Story 4.2: Claim the next ready Story\n' > "$SCRATCH/.ai-aftifacts/planning-artifacts/epics.md"
# The Dev worktree inherits BMAD from `staging`: the workflow the dispatch names, its engine, and the
# shipped override the build must honour.
cp -R "$PROJECT_ROOT/_bmad" "$SCRATCH/_bmad"
rm -rf "$SCRATCH/_bmad/custom"
mkdir -p "$SCRATCH/_bmad/custom" "$SCRATCH/.claude/skills"
cp "$PROJECT_ROOT/bmad-custom/bmad-build-auto.toml" "$SCRATCH/_bmad/custom/"
cp -R "$PROJECT_ROOT/.claude/skills/bmad-build-auto" "$SCRATCH/.claude/skills/"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "context, plan and spec"
git -C "$SCRATCH" push --quiet origin HEAD:staging
git -C "$FACTORY_HOME/gate" fetch --quiet origin
git -C "$FACTORY_HOME/gate/merge" reset --quiet --hard origin/staging
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4405-session.txt" 2>&1
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4405-harness.txt"` prints `3`  

**When** the DM claims Story `4-2` for `lab-1` and the Dev Agent runs `bmad-build-auto` to its end  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4405-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4405-claim.json"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
SPEC_REL=".ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md"
BASE=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
# Self-check: each poll pattern reads the unquoted and the quoted spelling alike.
printf -- "status: in-review\nstatus: 'in-review'\nstatus: blocked\nstatus: 'blocked'\n" \
  > "$RUN_DIR/evidence/tc-4405-status-fixture.md"
for want in in-review blocked; do
  grep -Ec -- "^status: ['\"]?${want}['\"]?$" "$RUN_DIR/evidence/tc-4405-status-fixture.md"
done > "$RUN_DIR/evidence/tc-4405-status-selfcheck.txt"
cat "$RUN_DIR/evidence/tc-4405-status-selfcheck.txt"
for _ in $(seq 1 720); do
  grep -Eq "^status: ['\"]?in-review['\"]?$" "$WORKTREE/$SPEC_REL" 2>/dev/null && break
  grep -Eq "^status: ['\"]?blocked['\"]?$" "$WORKTREE/$SPEC_REL" 2>/dev/null && break
  sleep 5
done
python3 - "$WORKTREE" "$SPEC_REL" "$BASE" > "$RUN_DIR/evidence/tc-4405-notes.txt" 2>&1 <<'PY'
import subprocess, sys
worktree, spec, base = sys.argv[1], sys.argv[2], sys.argv[3]

def git(*args):
    return subprocess.run(["git", "-C", worktree, *args], capture_output=True, text=True).stdout

commits = git("log", "--reverse", "--format=%H", f"{base}..HEAD").split()
notes = first_code = ""
for sha in commits:
    files = [f for f in git("show", "--name-only", "--format=", sha).splitlines() if f]
    if not notes:
        body = git("show", f"{sha}:{spec}")
        if "## Implementation Notes" in body:
            notes = sha
    if not first_code and any(f != spec for f in files):
        first_code = sha
print("notes", notes or "none")
print("first_code", first_code or "none")
print("notes_before_code", bool(notes) and bool(first_code) and commits.index(notes) < commits.index(first_code))
if notes:
    message = git("log", "-1", "--format=%B", notes)
    print("trailers", "Factory-Agent: lab-1-dev" in message and "Factory-Role: dev" in message)
    print("heading_once", git("show", f"{notes}:{spec}").count("## Implementation Notes"))
PY
cat "$RUN_DIR/evidence/tc-4405-notes.txt"
```  
**Then** the status patterns read both spellings — verify: `grep -c '^2$' "$RUN_DIR/evidence/tc-4405-status-selfcheck.txt"` prints `2`  
**And** the Dev wrote the notes before any code commit — verify: `grep -c '^notes_before_code True$' "$RUN_DIR/evidence/tc-4405-notes.txt"` prints `1`  
**And** the heading appears once in the spec — verify: `grep -c '^heading_once 1$' "$RUN_DIR/evidence/tc-4405-notes.txt"` prints `1`  
**And** that commit carries both trailers — verify: `grep -c '^trailers True$' "$RUN_DIR/evidence/tc-4405-notes.txt"` prints `1`  
**And** the run reached `in-review` — verify: `grep -Ec "^status: ['\"]?in-review['\"]?$" "$WORKTREE/$SPEC_REL"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4405
```
