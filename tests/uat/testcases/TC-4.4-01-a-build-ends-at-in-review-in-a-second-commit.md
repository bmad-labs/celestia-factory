# TC-4.4-01: A real build ends at `in-review` in a second commit with one result line

Proves Story 4.4 acceptance criterion 1 (`epics.md:1299-1300`): the shipped `_bmad/custom/bmad-build-auto.toml`
flips a run's final `done` to `in-review` in a second local commit that carries both Factory trailers, touches
only the Story spec, and prints one `FACTORY_RESULT status=in-review spec=… head=…` line.

**Status**: BLOCKED — needs one real `bmad-build-auto` run in a Lab session on the pinned Claude Code 2.1.308,
at the provider's cost. No agent may spend that turn; the User runs this case.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and the **real** pinned `claude`
copied from `~/.celestia/tools/claude/2.1.308/claude`. No real GitHub, keychain change or User tmux server is
touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The pinned Claude Code is installed on the VM (verify: `test -x ~/.celestia/tools/claude/2.1.308/claude; echo $?` prints `0`)  
- [ ] The shipped override is in the checkout (verify: `test -f "$PROJECT_ROOT/bmad-custom/bmad-build-auto.toml"; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.4-01: the hand-off commit moves `done` to `in-review` and prints one result line

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 (`on_complete`, the `FACTORY_RESULT` line); `research/bmad-flows.md`
R39; `bmad-custom/bmad-build-auto.toml` `[workflow] on_complete`; `epics.md` Story 4.4; FR-8, FR-30

**Given** a fresh harness home, its runner serving, a committed `epic-4-context.md`, a Story spec at  
`ready-for-dev`, and the real pinned Claude Code on the harness `PATH`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4401-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4401-harness.txt"
. "$HARNESS/env.sh"
cp ~/.celestia/tools/claude/2.1.308/claude /tmp/cfuat-37/tools/claude/2.1.308/claude
SCRATCH=/tmp/cfuat-37/scratch-4401
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 4 Context: the Story pipeline\n' > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "epic 4 context"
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
  > "$PLAN/spec-4-2-claim-the-next-ready-story.md"
cat > "$SCRATCH/.ai-aftifacts/planning-artifacts/epics.md" <<'MD'
# Epics

### Story 4.2: Claim the next ready Story

As the User, I want one claim per ready Story.
MD
# The Dev worktree inherits BMAD from `staging`: the workflow the dispatch names, its engine, and the
# shipped override the build must honour.
cp -R "$PROJECT_ROOT/_bmad" "$SCRATCH/_bmad"
rm -rf "$SCRATCH/_bmad/custom"
mkdir -p "$SCRATCH/_bmad/custom" "$SCRATCH/.claude/skills"
cp "$PROJECT_ROOT/bmad-custom/bmad-build-auto.toml" "$SCRATCH/_bmad/custom/"
cp -R "$PROJECT_ROOT/.claude/skills/bmad-build-auto" "$SCRATCH/.claude/skills/"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "plan for story 4.2"
git -C "$SCRATCH" push --quiet origin HEAD:staging
git -C "$FACTORY_HOME/gate" fetch --quiet origin
git -C "$FACTORY_HOME/gate/merge" reset --quiet --hard origin/staging
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4401-session.txt" 2>&1
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4401-harness.txt"` prints `3`  
**And** the plan carries Story `4-2` — verify: `grep -c '^  - id: 4-2$' "$PLAN/factory-plan.yaml"` prints `1`  

**When** the DM claims Story `4-2` for `lab-1` and the Dev Agent runs `bmad-build-auto` to its end  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4401-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4401-claim.json"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
SPEC_REL=".ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md"
SPEC="$WORKTREE/$SPEC_REL"
cp "$FACTORY_HOME/gate/merge/$SPEC_REL" "$RUN_DIR/evidence/tc-4401-seed.md"
# Self-check: each poll pattern reads the unquoted and the quoted spelling alike.
printf -- "status: in-review\nstatus: 'in-review'\nstatus: blocked\nstatus: 'blocked'\nstatus: done\nstatus: 'done'\n" \
  > "$RUN_DIR/evidence/tc-4401-status-fixture.md"
for want in in-review blocked done; do
  grep -Ec -- "^status: ['\"]?${want}['\"]?$" "$RUN_DIR/evidence/tc-4401-status-fixture.md"
done > "$RUN_DIR/evidence/tc-4401-status-selfcheck.txt"
cat "$RUN_DIR/evidence/tc-4401-status-selfcheck.txt"
for _ in $(seq 1 720); do
  grep -Eq "^status: ['\"]?in-review['\"]?$" "$SPEC" 2>/dev/null && break
  grep -Eq "^status: ['\"]?blocked['\"]?$" "$SPEC" 2>/dev/null && break
  sleep 5
done
cp "$SPEC" "$RUN_DIR/evidence/tc-4401-spec.md"
git -C "$WORKTREE" log --format='%H%x09%s' -5 > "$RUN_DIR/evidence/tc-4401-log.txt" 2>&1
git -C "$WORKTREE" log -1 --format='%B' > "$RUN_DIR/evidence/tc-4401-message.txt" 2>&1
git -C "$WORKTREE" show --name-only --format='' HEAD > "$RUN_DIR/evidence/tc-4401-files.txt" 2>&1
git -C "$WORKTREE" rev-parse HEAD > "$RUN_DIR/evidence/tc-4401-head.txt" 2>&1
WIN=$(tmux -L celestia list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
  | awk -F'|' -v p="$FACTORY_HOME_PHYSICAL/work/lab-1/story-4-2" '$2 == p {print $1}')
if [ -n "$WIN" ]; then
  tmux -L celestia capture-pane -p -t "factory:$WIN" -S -6000 > "$RUN_DIR/evidence/tc-4401-pane.txt" 2>&1
fi
# Part B: the flip alone, on a copy whose status starts single-quoted `done`.
FLIP="$WORKTREE/flip-check.md"
cp "$SPEC" "$FLIP"
sed -i '' -E "s|^status: .*|status: 'done'|" "$FLIP"
cp "$FLIP" "$RUN_DIR/evidence/tc-4401-flip-before.md"
cd "$WORKTREE"
~/.celestia/tools/claude/2.1.308/claude -p \
  "Read _bmad/custom/bmad-build-auto.toml. Follow only step 1 of its on_complete rule for the file $FLIP, then stop." \
  --allowedTools "Read,Edit" > "$RUN_DIR/evidence/tc-4401-flip-console.txt" 2>&1
cp "$FLIP" "$RUN_DIR/evidence/tc-4401-flip-after.md"
rm -f "$FLIP"
diff -u "$RUN_DIR/evidence/tc-4401-flip-before.md" "$RUN_DIR/evidence/tc-4401-flip-after.md" \
  > "$RUN_DIR/evidence/tc-4401-flip-diff.txt" 2>&1
```  
**Then** the status patterns read both spellings — verify: `grep -c '^2$' "$RUN_DIR/evidence/tc-4401-status-selfcheck.txt"` prints `3`  
**And** the spec's frontmatter reads `in-review` — verify: `grep -Ec "^status: ['\"]?in-review['\"]?$" "$RUN_DIR/evidence/tc-4401-spec.md"` prints `1`  
**And** the last commit's subject is the hand-off and it carries both trailers — verify: `grep -c '^chore: hand off story at in-review$' "$RUN_DIR/evidence/tc-4401-message.txt"` prints `1`, `grep -c '^Factory-Agent: lab-1-dev$' "$RUN_DIR/evidence/tc-4401-message.txt"` prints `1`, and `grep -c '^Factory-Role: dev$' "$RUN_DIR/evidence/tc-4401-message.txt"` prints `1`  
**And** that commit changed only the Story spec — verify: `grep -vc '^$' "$RUN_DIR/evidence/tc-4401-files.txt"` prints `1` and `grep -c 'spec-4-2-claim-the-next-ready-story.md$' "$RUN_DIR/evidence/tc-4401-files.txt"` prints `1`  
**And** the pane holds one result line whose `head` is the commit just read — verify: `grep -c "FACTORY_RESULT status=in-review spec=.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md head=$(cat "$RUN_DIR/evidence/tc-4401-head.txt")" "$RUN_DIR/evidence/tc-4401-pane.txt"` prints `1`  
**And** the file holds no `status: done` — verify: `grep -Ec "^status: ['\"]?done['\"]?$" "$RUN_DIR/evidence/tc-4401-spec.md"` prints `0`  
**And** the flip finds the single-quoted `done` and changed that one line only — verify: `grep -cE '^[-+][^-+]' "$RUN_DIR/evidence/tc-4401-flip-diff.txt"` prints `2`, `grep -c "^status: 'done'$" "$RUN_DIR/evidence/tc-4401-flip-before.md"` prints `1`, and `grep -c "^+status: 'in-review'$" "$RUN_DIR/evidence/tc-4401-flip-diff.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4401
```
