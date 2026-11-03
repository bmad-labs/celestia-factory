# TC-4.3-03: The Dev Agent reads the Handover Note first and moves the run to `building`

Proves Story 4.3 acceptance criterion 4 (`epics.md:1282-1283`): the Dev Agent session boots by reading the
Story's last Handover Note, then moves the run to `building` with `celestia run set`; the runner accepts
that move only from the Dev Agent.

**Status**: BLOCKED — needs one real Claude Code 2.1.308 turn, and no agent may spend it. The sleeping
stand-in writes no boot order (run `tests/uat/run/2026-11-03-11/` stayed `claimed`, the pane showed no
`records tail`). The skill text order is proved by
`runtime/celestia/shared/files/repositories/test_dev_skill_boot.py::test_should_move_the_run_after_the_handover_note_when_the_dev_boots`;
this case stays for the User to run with the pinned binary, at the provider's cost.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, and the **real** pinned `claude` at `/tmp/cfuat-37/tools/claude/2.1.308/claude` copy of
`~/.celestia/tools/claude/2.1.308/claude`, with the guest's LiteLLM key already in the guest keychain. One
real Dev Agent session runs, at the provider's cost. No real GitHub, keychain change or User tmux server is
touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The pinned Claude Code is installed on the VM (verify: `test -x ~/.celestia/tools/claude/2.1.308/claude; echo $?` prints `0`)  
- [ ] The guest keychain item `factory-macos-vm-litellm` answers (verify: `security find-generic-password -s factory-macos-vm-litellm -a claude >/dev/null; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.3-03: a handover note is read first, then the run reads `building`

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 (Boot, and the Dev Agent writes `building`);
`skills/factory-dev/SKILL.md` `## Boot`; `designs/README.md:163` (the `claimed` → `building` row and its
`dev` writer); `03-ingress-api/rpc/agent.run.set.md`; `epics.md` Story 4.3; FR-35

**Given** a fresh harness home with the plan of TC-4.3-01, its runner serving, a seeded Handover Note for  
`lab-1-dev`, the real pinned Claude Code on the harness `PATH`, and Story `4-2` unclaimed  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4303-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4303-harness.txt"
. "$HARNESS/env.sh"
cp ~/.celestia/tools/claude/2.1.308/claude /tmp/cfuat-37/tools/claude/2.1.308/claude
SCRATCH=/tmp/cfuat-37/scratch-4303
git clone --quiet "$UAT_ORIGIN" "$SCRATCH"
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 4 context\n' > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
printf '# Epics\n\n### Story 4.2: Claim\n' >> "$SCRATCH/.ai-aftifacts/planning-artifacts/epics.md"
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SCRATCH" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "context and epics"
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
# The Handover Note the Dev Agent must read first: the canon record of the last Story session.
mkdir -p "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev"
python3 - "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/handovers.jsonl" <<'PY'
import hashlib, json, sys
note = "Story 4-1 closed; Story 4-2 is next. The claim's SHA is the branch point."
digest = hashlib.sha256(note.encode()).hexdigest()
record = {
    "id": "0199a6f0-0500-7000-8000-000000000500",
    "time": "2026-11-03T08:00:00Z",
    "agent": "lab-1-dev",
    "kind": "handover.written",
    "request_id": "lab-1-dev:handover:story",
    "scope": "story",
    "story_id": "4-1",
    "text": note,
    "sha256": digest,
}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(record) + "\n")
print("handover seeded")
PY
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4303-session.txt" 2>&1
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4303-harness.txt"` prints `3`  
**And** the Dev Agent's folder holds one Handover Note — verify: `grep -c '"kind":"handover.written"' "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/handovers.jsonl"` prints `1`  

**When** the DM claims Story `4-2` for `lab-1` and the Dev Agent session boots  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4303-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4303-claim.json"
for _ in $(seq 1 60); do
  grep -q '"to": "building"' "$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl" && break
  sleep 5
done
cp "$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl" "$RUN_DIR/evidence/tc-4303-state.jsonl"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
WIN=$(tmux -L celestia list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
  | awk -F'|' -v p="$FACTORY_HOME_PHYSICAL/work/lab-1/story-4-2" '$2 == p {print $1}')
if [ -z "$WIN" ]; then echo "dev-window-missing" >&2; exit 1; fi
tmux -L celestia capture-pane -p -t "factory:$WIN" -S -4000 \
  > "$RUN_DIR/evidence/tc-4303-pane.txt" 2>&1
python3 - "$RUN_DIR/evidence/tc-4303-pane.txt" "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-dev/handovers.jsonl" \
  > "$RUN_DIR/evidence/tc-4303-order.txt" 2>&1 <<'PY'
import sys
pane = open(sys.argv[1], encoding="utf-8", errors="replace").read()
note = "Story 4-1 closed; Story 4-2 is next"
read = pane.index("records tail") if "records tail" in pane else -1
work = pane.index("bmad-build-auto") if "bmad-build-auto" in pane else -1
print("note-command", read >= 0)
print("note-before-build", read >= 0 and (work < 0 or read < work))
PY
```  
**Then** the claim answered `ok` with `to: claimed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4303-claim.json"` prints `ok claimed`  
**And** the run reads `building` and the record's writer is `lab-1-dev` — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; last=rows[-1]; print(last["from"], last["to"], last["agent"])' "$RUN_DIR/evidence/tc-4303-state.jsonl"` prints `claimed building lab-1-dev`  
**And** the pane shows the Handover Note read before `bmad-build-auto` — verify: `grep -c '^note-command True$' "$RUN_DIR/evidence/tc-4303-order.txt"` prints `1` and `grep -c '^note-before-build True$' "$RUN_DIR/evidence/tc-4303-order.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4303
```
