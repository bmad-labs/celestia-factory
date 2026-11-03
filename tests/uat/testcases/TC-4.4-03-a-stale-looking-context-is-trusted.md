# TC-4.4-03: A fresh worktree trusts the committed epic context and recompiles nothing

Proves Story 4.4 acceptance criterion 2, first half (`epics.md:1301`): every planning file is newer than
`epic-4-context.md`, and the run still trusts the committed context, reaches review, and makes no commit
that touches the context.

**Status**: BLOCKED — needs one real `bmad-build-auto` run on the pinned Claude Code 2.1.308, at the
provider's cost. No agent may spend that turn; the User runs this case.

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/`,
a scratch home `/tmp/cfuat-37/home` served by the real `runner_app.py`, and the **real** pinned `claude`.
A fresh clone makes every file newer than the committed context, and the case moves the context's mtime to
0 so the staleness is impossible to miss. No real GitHub, keychain change or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The pinned Claude Code is installed on the VM (verify: `test -x ~/.celestia/tools/claude/2.1.308/claude; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.4-03: a context older than the plan is still trusted, and no compile commit appears

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 (persistent facts); `research/bmad-flows.md` R39, R56;
`bmad-custom/bmad-build-auto.toml` `persistent_facts[0]` ("Do not compare file modification times");
`epics.md` Story 4.4; FR-30

**Given** a fresh harness home whose `staging` tree holds the plan, the Story spec and `epic-4-context.md`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4403-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4403-harness.txt"
. "$HARNESS/env.sh"
cp ~/.celestia/tools/claude/2.1.308/claude /tmp/cfuat-37/tools/claude/2.1.308/claude
SCRATCH=/tmp/cfuat-37/scratch-4403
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
  > "$RUN_DIR/evidence/tc-4403-session.txt" 2>&1
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4403-harness.txt"` prints `3`  
**And** `staging` holds one committed context — verify: `git -C "$SCRATCH" ls-tree -r --name-only origin/staging | grep -c 'epic-4-context.md'` prints `1`  

**When** the DM claims Story `4-2` for `lab-1`, the context's mtime is set behind every planning file, and  
the Dev Agent runs `bmad-build-auto` to its end  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4403-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4403-claim.json"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
SPEC="$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md"
CONTEXT="$WORKTREE/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
for _ in $(seq 1 120); do test -f "$CONTEXT" && break; sleep 5; done
touch -t 202001010000 "$CONTEXT"
touch "$WORKTREE/.ai-aftifacts/planning-artifacts/epics.md" "$WORKTREE/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
python3 - "$CONTEXT" "$WORKTREE/.ai-aftifacts/planning-artifacts/epics.md" > "$RUN_DIR/evidence/tc-4403-mtime.txt" <<'PY'
import os, sys
print("context", int(os.stat(sys.argv[1]).st_mtime))
print("epics", int(os.stat(sys.argv[2]).st_mtime))
PY
cat "$RUN_DIR/evidence/tc-4403-mtime.txt"
# Self-check: each poll pattern reads the unquoted and the quoted spelling alike.
printf -- "status: in-review\nstatus: 'in-review'\nstatus: blocked\nstatus: 'blocked'\n" \
  > "$RUN_DIR/evidence/tc-4403-status-fixture.md"
for want in in-review blocked; do
  grep -Ec -- "^status: ['\"]?${want}['\"]?$" "$RUN_DIR/evidence/tc-4403-status-fixture.md"
done > "$RUN_DIR/evidence/tc-4403-status-selfcheck.txt"
cat "$RUN_DIR/evidence/tc-4403-status-selfcheck.txt"
for _ in $(seq 1 720); do
  grep -Eq "^status: ['\"]?in-review['\"]?$" "$SPEC" 2>/dev/null && break
  grep -Eq "^status: ['\"]?blocked['\"]?$" "$SPEC" 2>/dev/null && break
  sleep 5
done
cp "$SPEC" "$RUN_DIR/evidence/tc-4403-spec.md"
git -C "$WORKTREE" log --name-only --format='%s' -- '.ai-aftifacts/implementation-artifacts/epic-4-context.md' \
  > "$RUN_DIR/evidence/tc-4403-context-log.txt" 2>&1
git -C "$WORKTREE" hash-object "$CONTEXT" > "$RUN_DIR/evidence/tc-4403-context-blob.txt" 2>&1
git -C "$SCRATCH" rev-parse origin/staging:.ai-aftifacts/implementation-artifacts/epic-4-context.md \
  > "$RUN_DIR/evidence/tc-4403-staging-blob.txt" 2>&1
```  
**Then** the context is older than the plan files — verify: `python3 -c 'import sys; rows=dict(l.split() for l in open(sys.argv[1])); print(int(rows["context"]) < int(rows["epics"]))' "$RUN_DIR/evidence/tc-4403-mtime.txt"` prints `True`  
**And** the status patterns read both spellings — verify: `grep -c '^2$' "$RUN_DIR/evidence/tc-4403-status-selfcheck.txt"` prints `2`  
**And** the run reached review instead of recompiling — verify: `grep -Ec "^status: ['\"]?in-review['\"]?$" "$RUN_DIR/evidence/tc-4403-spec.md"` prints `1`  
**And** no commit in the worktree touched the context — verify: `grep -vc '^$' "$RUN_DIR/evidence/tc-4403-context-log.txt"` prints `0`  
**And** the context is the committed one, byte for byte — verify: `cmp -s "$RUN_DIR/evidence/tc-4403-context-blob.txt" "$RUN_DIR/evidence/tc-4403-staging-blob.txt"; echo $?` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4403
```
