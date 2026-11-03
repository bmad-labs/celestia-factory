# TC-4.3-02: The dispatch prompt names the plan on a first run and the spec on a later one

Proves Story 4.3 acceptance criterion 3 (`epics.md:1278-1280`): a first run's prompt names
`bmad-build-auto` with the Story id and its `### Story <N>.<M>` section in `epics.md`, and a later run's
prompt names the story spec path the Lab already holds. The prompt is the last argument of the launched
`claude` argv; the stand-in records that argv in `registry/claude-argv.jsonl` before it sleeps, so the case
reads the real prompt. A third run proves the dispatch refuses a Story the worktree holds two specs for
(`CF610`): the claim stands and no second window opens.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`), 13/13 checks.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, and a `claude` stand-in that records each launch's argv in
`$FACTORY_HOME/registry/claude-argv.jsonl` before it sleeps. No real GitHub, keychain, product repo or User
tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.3-02: the first prompt names the Story section, the later one the spec path

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 (the two dispatch rows), AD-1 (Boot); `epics.md`
`### Story 4.3`; `shared/domain/rules/dispatch_prompt.py`; FR-30; `epics.md` Story 4.3

**Given** a fresh harness home with the plan of TC-4.3-01, its runner serving, and Story `4-2` unclaimed  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4302-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4302-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
esac
exec python3 "{harness}/claude-stand-in.py" "$@"
''')
path.chmod(0o755)
PY
. "$HARNESS/env.sh"
rm -f "$FACTORY_HOME/registry/claude-argv.jsonl"
SCRATCH=/tmp/cfuat-37/scratch-4302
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
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4302-session.txt" 2>&1
```  
**Then** the harness printed the three `exit=0` lines — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4302-harness.txt"` prints `3`  
**And** `epics.md` on `staging` holds the Story section — verify: `git --git-dir "$UAT_ORIGIN" show staging:.ai-aftifacts/planning-artifacts/epics.md | grep -c '^### Story 4.2'` prints `1`  

**When** the DM claims Story `4-2` for `lab-1`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4302-claim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4302-claim.json"
for _ in $(seq 1 10); do test -s "$FACTORY_HOME/registry/claude-argv.jsonl" && break; sleep 1; done
cp "$FACTORY_HOME/registry/claude-argv.jsonl" "$RUN_DIR/evidence/tc-4302-first-argv.jsonl"
python3 - "$RUN_DIR/evidence/tc-4302-first-argv.jsonl" \
  > "$RUN_DIR/evidence/tc-4302-first-prompt.txt" 2>&1 <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
print(rows[-1]["argv"][-1])
PY
cat "$RUN_DIR/evidence/tc-4302-first-prompt.txt"
```  
**Then** the claim answered `ok` with `to: claimed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4302-claim.json"` prints `ok claimed`  
**And** the Dev Agent's first prompt names `bmad-build-auto`, Story `4-2` and its `### Story 4.2` section — verify: `grep -c 'bmad-build-auto' "$RUN_DIR/evidence/tc-4302-first-prompt.txt"` prints `1` and `grep -c '### Story 4.2' "$RUN_DIR/evidence/tc-4302-first-prompt.txt"` prints `1` and `grep -c 'Load the factory-dev skill and follow its boot read order' "$RUN_DIR/evidence/tc-4302-first-prompt.txt"` prints `1`  

**When** the Lab writes a story spec into the worktree and the DM claims the Story again after a build  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
printf -- "---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n" \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md"
# The run is `claimed`; a second claim is CF302, so the case seeds the `building` move the Dev Agent makes.
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl" <<'PY'
import json, sys
path = sys.argv[1]
rows = [json.loads(line) for line in open(path, encoding="utf-8")]
last = dict(rows[-1])
last["id"] = "0199a6f0-0300-7000-8000-000000000300"
last["request_id"] = "lab-1-dev:run:4-2:building"
last["agent"] = "lab-1-dev"
last["from"], last["to"] = "claimed", "building"
last.pop("sha", None)
rows.append(last)
open(path, "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
print("seeded building")
PY
python3 -c 'import os,sys; os.utime(sys.argv[1], (0, 0))' \
  "$WORKTREE/.ai-aftifacts/implementation-artifacts/epic-4-context.md"
WIN=$(tmux -L celestia list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
  | awk -F'|' -v p="$FACTORY_HOME_PHYSICAL/work/lab-1/story-4-2" '$2 == p {print $1}')
if [ -z "$WIN" ]; then echo "dev-window-missing" >&2; exit 1; fi
tmux -L celestia kill-window -t "factory:$WIN"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4302-reclaim.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:2", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4302-reclaim.json"
for _ in $(seq 1 10); do if [ -f "$FACTORY_HOME/registry/claude-argv.jsonl" ] && [ "$(wc -l < "$FACTORY_HOME/registry/claude-argv.jsonl")" -ge 2 ]; then break; fi; sleep 1; done
cp "$FACTORY_HOME/registry/claude-argv.jsonl" "$RUN_DIR/evidence/tc-4302-later-argv.jsonl"
python3 - "$RUN_DIR/evidence/tc-4302-later-argv.jsonl" \
  > "$RUN_DIR/evidence/tc-4302-later-prompt.txt" 2>&1 <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
print(rows[-1]["argv"][-1])
PY
cat "$RUN_DIR/evidence/tc-4302-later-prompt.txt"
stat -f '%m' "$WORKTREE/.ai-aftifacts/implementation-artifacts/epic-4-context.md" \
  > "$RUN_DIR/evidence/tc-4302-context-mtime.txt" 2>&1
```  
**Then** the second claim answered `ok` with `from: building` and `to: claimed` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["from"], d["to"])' "$RUN_DIR/evidence/tc-4302-reclaim.json"` prints `building claimed`  
**And** the later prompt names the existing spec path and no plan section — verify: `grep -c '.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md' "$RUN_DIR/evidence/tc-4302-later-prompt.txt"` prints `1` and `grep -c '### Story' "$RUN_DIR/evidence/tc-4302-later-prompt.txt"` prints `0`  
**And** the committed epic context was touched, so its mtime moved off the 1970 value the case set — verify: `test "$(cat "$RUN_DIR/evidence/tc-4302-context-mtime.txt")" -gt 0; echo $?` prints `0`  

**When** the worktree holds two specs for the Story and the DM claims it again  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-2"
printf -- "---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n" \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story-again.md"
# The dispatch refuses CF602 while a live Dev Agent holds the Story, so free it first.
WIN=$(tmux -L celestia list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
  | awk -F'|' -v p="$FACTORY_HOME_PHYSICAL/work/lab-1/story-4-2" '$2 == p {print $1}')
if [ -z "$WIN" ]; then echo "dev-window-missing" >&2; exit 1; fi
tmux -L celestia kill-window -t "factory:$WIN"
# `building` -> `claimed` is the DM's re-dispatch row; the run is `claimed` now, so seed the boot move again.
python3 - "$FACTORY_HOME/gate/state/.factory/runs/4-2/state.jsonl" <<'PY'
import json, sys
path = sys.argv[1]
rows = [json.loads(line) for line in open(path, encoding="utf-8")]
last = dict(rows[-1])
last["id"] = "0199a6f0-0300-7000-8000-000000000302"
last["request_id"] = "lab-1-dev:run:4-2:building-2"
last["agent"] = "lab-1-dev"
last["from"], last["to"] = "claimed", "building"
last.pop("sha", None)
rows.append(last)
open(path, "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
print("seeded building")
PY
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4302-ambiguous.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:3", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4302-ambiguous.json"
sleep 2
tmux -L celestia list-windows -t factory -F '#{window_index}|#{pane_current_path}' \
  > "$RUN_DIR/evidence/tc-4302-windows.txt" 2>&1
python3 - "$RUN_DIR/evidence/runner.log" > "$RUN_DIR/evidence/tc-4302-cf610.txt" 2>&1 <<'PY'
import sys
lines = [line for line in open(sys.argv[1], encoding="utf-8", errors="replace") if "more than one spec file" in line]
line = lines[0] if lines else ""
print("cf610", bool(lines), "spec-4-2-claim-the-next-ready-story.md" in line,
      "spec-4-2-claim-the-next-ready-story-again.md" in line)
PY
cat "$RUN_DIR/evidence/tc-4302-cf610.txt"
```  
**Then** the third claim still answered `ok` with `to: claimed`, because a dispatch refusal is logged — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["to"])' "$RUN_DIR/evidence/tc-4302-ambiguous.json"` prints `ok claimed`  
**And** the runner refused the dispatch as `CF610` and named both spec files — verify: `grep -c '^cf610 True True True$' "$RUN_DIR/evidence/tc-4302-cf610.txt"` prints `1`  
**And** no second window opened in the worktree — verify: `grep -c '|'"$FACTORY_HOME_PHYSICAL"'/work/lab-1/story-4-2$' "$RUN_DIR/evidence/tc-4302-windows.txt"` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf /tmp/cfuat-37/scratch-4302
```
