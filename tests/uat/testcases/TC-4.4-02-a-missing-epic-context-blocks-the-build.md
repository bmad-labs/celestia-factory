# TC-4.4-02: A missing epic context halts the build at `blocked`

Proves Story 4.4 acceptance criterion 2, second half (`epics.md:1301`): with no
`epic-<N>-context.md`, the run halts `blocked` with blocking condition `epic context missing`, the spec
carries `status: blocked`, no context file appears, and no hand-off commit is made.

**Status**: BLOCKED — needs one real `bmad-build-auto` run on the pinned Claude Code 2.1.308, at the
provider's cost. No agent may spend that turn; the User runs this case.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and the **real** pinned `claude`.
The `staging` tree deliberately holds no epic context. No real GitHub, keychain change or User tmux server
is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The pinned Claude Code is installed on the VM (verify: `test -x ~/.celestia/tools/claude/2.1.308/claude; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.4-02: no epic context means `blocked`, no compile and no hand-off

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 (persistent facts); `research/bmad-flows.md` R39, R56;
`bmad-custom/bmad-build-auto.toml` `persistent_facts[0]`; `epics.md` Story 4.4; FR-30

**Given** a fresh harness home whose `staging` tree holds the plan and the Story spec but **no**  
`epic-4-context.md`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4402-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4402-harness.txt"
. "$HARNESS/env.sh"
cp ~/.celestia/tools/claude/2.1.308/claude /tmp/cfuat-37/tools/claude/2.1.308/claude
SCRATCH=/tmp/cfuat-37/scratch-4402
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
PLAN="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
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
# The Dev worktree inherits BMAD from `staging`: the workflow the dispatch names, its engine, and the
# shipped override the build must honour.
cp -R "$PROJECT_ROOT/_bmad" "$SCRATCH/_bmad"
rm -rf "$SCRATCH/_bmad/custom"
mkdir -p "$SCRATCH/_bmad/custom" "$SCRATCH/.claude/skills"
cp "$PROJECT_ROOT/bmad-custom/bmad-build-auto.toml" "$SCRATCH/_bmad/custom/"
cp -R "$PROJECT_ROOT/.claude/skills/bmad-build-auto" "$SCRATCH/.claude/skills/"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "plan without a context"
git -C "$SCRATCH" push --quiet origin HEAD:staging
git -C "$FACTORY_HOME/gate" fetch --quiet origin
git -C "$FACTORY_HOME/gate/merge" reset --quiet --hard origin/staging
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4402-session.txt" 2>&1
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4402-harness.txt"` prints `3`  
**And** `staging` holds no epic context — verify: `git -C "$SCRATCH" ls-tree -r --name-only origin/staging | grep -c 'epic-4-context.md'` prints `0`  

**When** the DM claims Story `4-2` for `lab-1` and the Dev Agent starts `bmad-build-auto`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4402-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4402-claim.json"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
SPEC="$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md"
# Self-check: the poll pattern reads the unquoted and the quoted spelling alike.
printf -- "status: blocked\nstatus: 'blocked'\n" > "$RUN_DIR/evidence/tc-4402-status-fixture.md"
grep -Ec "^status: ['\"]?blocked['\"]?$" "$RUN_DIR/evidence/tc-4402-status-fixture.md" \
  > "$RUN_DIR/evidence/tc-4402-status-selfcheck.txt"
cat "$RUN_DIR/evidence/tc-4402-status-selfcheck.txt"
for _ in $(seq 1 240); do
  grep -Eq "^status: ['\"]?blocked['\"]?$" "$SPEC" 2>/dev/null && break
  sleep 5
done
cp "$SPEC" "$RUN_DIR/evidence/tc-4402-spec.md"
git -C "$WORKTREE" log --format='%H%x09%s' -5 > "$RUN_DIR/evidence/tc-4402-log.txt" 2>&1
git -C "$WORKTREE" status --porcelain > "$RUN_DIR/evidence/tc-4402-status.txt" 2>&1
ls "$WORKTREE/.ai-aftifacts/implementation-artifacts" > "$RUN_DIR/evidence/tc-4402-files.txt" 2>&1
WIN=$(tmux -L celestia list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
  | awk -F'|' -v p="$FACTORY_HOME_PHYSICAL/work/lab-1/story-4-2" '$2 == p {print $1}')
if [ -n "$WIN" ]; then
  tmux -L celestia capture-pane -p -t "factory:$WIN" -S -6000 > "$RUN_DIR/evidence/tc-4402-pane.txt" 2>&1
fi
```  
**Then** the status pattern reads both spellings — verify: `grep -c '^2$' "$RUN_DIR/evidence/tc-4402-status-selfcheck.txt"` prints `1`  
**And** the spec's frontmatter reads `blocked` — verify: `grep -Ec "^status: ['\"]?blocked['\"]?$" "$RUN_DIR/evidence/tc-4402-spec.md"` prints `1`  
**And** the spec records the mapped condition — verify: `grep -c '^Blocking condition: epic context missing$' "$RUN_DIR/evidence/tc-4402-spec.md"` prints `1`  
**And** the pane names the blocking condition — verify: `grep -c 'epic context missing' "$RUN_DIR/evidence/tc-4402-pane.txt"` prints `1` or more  
**And** no context file was compiled — verify: `grep -c 'epic-4-context.md' "$RUN_DIR/evidence/tc-4402-files.txt"` prints `0`  
**And** no hand-off commit exists — verify: `grep -c 'chore: hand off story at in-review' "$RUN_DIR/evidence/tc-4402-log.txt"` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4402
```
