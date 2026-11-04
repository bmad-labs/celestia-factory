# TC-4.10-01: `worktrees.json` follows the worktree on every loop

Proves Story 4.10 acceptance criterion 1, second half (`epics.md:1432-1433`, AD-11 `:328`, AD-8 `:263`):
a `worktrees.json` entry seeded with a stale `head` and `dirty: false` is rewritten by a `loop` pass to
the worktree's real `HEAD` and `dirty: true` once the Dev Agent leaves an uncommitted file, and a later
pass that changes nothing writes no second version.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`), 6/6 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, and a Story `4-10` worktree on `story/4-10-see-lab-work` cloned from the stand-in origin.
The loop runs every 60 s. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.10-01: one loop makes `head` the real `HEAD` and `dirty` true

**Priority**: Critical
**Design Ref**: `06-data-modeling/worktrees.jsonc:15`; AD-11 `:328` (the runner is the one writer);
AD-8 `:263` (the worktree depths); `modules/delivery/usecases/refresh_worktrees_usecase.py`;
`epics.md` Story 4.10

**Given** a fresh harness home and a Story `4-10` worktree whose entry holds a head the branch has moved past  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4101-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4101-harness.txt"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-10"
git clone --quiet "$UAT_ORIGIN" "$WORKTREE"
git -C "$WORKTREE" switch --quiet -c story/4-10-see-lab-work
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
printf -- '---\ntitle: Shared Agents see Lab work in progress\nstatus: in-progress\n---\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-10-see-lab-work.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "claim"
git -C "$WORKTREE" rev-parse HEAD > "$RUN_DIR/evidence/tc-4101-head.txt"
git --git-dir "$UAT_ORIGIN" rev-parse main > "$RUN_DIR/evidence/tc-4101-stale.txt"
# `commit_state` moves aside every `.factory/` path the runner's write journal does not name, and the journal
# is read once per runner process: the seed lands between two lifetimes. Stop the runner, seed, name the
# path, start it again.
pgrep -f "runner_app.py --home /tmp/cfuat-37" | xargs kill 2>/dev/null || true
for _ in $(seq 1 30); do
  pgrep -f "runner_app.py --home /tmp/cfuat-37" > /dev/null || break
  sleep 1
done
pgrep -f "runner_app.py --home /tmp/cfuat-37" | xargs kill -9 2>/dev/null || true
python3 - "$FACTORY_HOME" "$(cat "$RUN_DIR/evidence/tc-4101-stale.txt")" <<'PY'
import json, pathlib, sys
home, stale = pathlib.Path(sys.argv[1]), sys.argv[2]
worktrees = home / "gate/state/.factory/worktrees.json"
worktrees.parent.mkdir(parents=True, exist_ok=True)
worktrees.write_text(json.dumps({
    "updated_at": "2026-11-04T08:00:00Z",
    "worktrees": [{
        "path": str(home / "work/lab-1/story-4-10"), "kind": "story", "owner": "lab-1-dev",
        "lab_id": "lab-1", "story_id": "4-10", "branch": "story/4-10-see-lab-work",
        "head": stale, "dirty": False,
    }],
}), encoding="utf-8")
print("seeded stale head", stale)
PY
grep -qx 'worktrees.json' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'worktrees.json' >> "$FACTORY_HOME/registry/write-journal.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-4101-pass-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4101-pass-harness.txt"
cp "$FACTORY_HOME/gate/state/.factory/worktrees.json" "$RUN_DIR/evidence/tc-4101-seeded.json"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4101-harness.txt"` prints `3`)  
**And** the runner started again over the seeded home (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4101-pass-harness.txt"` prints `3`)  
**And** the seed names a head the branch has moved past and reads clean (verify: `python3 -c 'import json,sys; e=json.load(open(sys.argv[1]))["worktrees"][0]; print(e["head"] != sys.argv[2], e["dirty"], e["branch"])' "$RUN_DIR/evidence/tc-4101-seeded.json" "$(cat "$RUN_DIR/evidence/tc-4101-head.txt")"` prints `True False story/4-10-see-lab-work`)  

**When** the Dev Agent writes an uncommitted file and one loop pass runs  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-10"
WORKTREES="$FACTORY_HOME/gate/state/.factory/worktrees.json"
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["updated_at"])' "$WORKTREES" \
  > "$RUN_DIR/evidence/tc-4101-before.txt"
printf 'work in progress\n' > "$WORKTREE/notes-from-the-dev.md"
for _ in $(seq 1 40); do
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["worktrees"][0]["dirty"])' \
    "$WORKTREES" 2>/dev/null | grep -qx True && break
  sleep 5
done
cp "$WORKTREES" "$RUN_DIR/evidence/tc-4101-worktrees.json"
find "$FACTORY_HOME/gate/state/.factory/archive/worktrees" -name '*.json' 2>/dev/null \
  > "$RUN_DIR/evidence/tc-4101-archive-after.txt"
# The refresh is the first entry of the 60 s `loop` timer, and a pass that finds no change writes nothing, so
# the file alone cannot show it ran. One interval after the write, the second pass has run.
WROTE=$(python3 -c 'import json,sys; from datetime import datetime,timezone; print(int(datetime.strptime(json.load(open(sys.argv[1]))["updated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()))' "$WORKTREES")
while [ $(( $(date -u +%s) - WROTE )) -lt 70 ]; do sleep 5; done
cp "$WORKTREES" "$RUN_DIR/evidence/tc-4101-quiet.json"
date -u +%s > "$RUN_DIR/evidence/tc-4101-quiet-at.txt"
find "$FACTORY_HOME/gate/state/.factory/archive/worktrees" -name '*.json' 2>/dev/null \
  > "$RUN_DIR/evidence/tc-4101-archive-quiet.txt"
cat "$RUN_DIR/evidence/tc-4101-worktrees.json" "$RUN_DIR/evidence/tc-4101-quiet.json"
```
**Then** `head` is the worktree's real `HEAD` (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["worktrees"][0]["head"] == sys.argv[2])' "$RUN_DIR/evidence/tc-4101-worktrees.json" "$(cat "$RUN_DIR/evidence/tc-4101-head.txt")"` prints `True`)  
**And** `dirty` is true (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["worktrees"][0]["dirty"])' "$RUN_DIR/evidence/tc-4101-worktrees.json"` prints `True`)  
**And** the pass wrote the file, at a new `updated_at` (verify: `test "$(cat "$RUN_DIR/evidence/tc-4101-before.txt")" != "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["updated_at"])' "$RUN_DIR/evidence/tc-4101-worktrees.json")"; echo $?` prints `0`)  
**And** the quiet read came one `loop` interval after the write, so a second refresh pass ran (verify: `python3 -c 'import json,sys; from datetime import datetime,timezone; w=int(datetime.strptime(json.load(open(sys.argv[1]))["updated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()); print(int(open(sys.argv[2]).read()) - w >= 60)' "$RUN_DIR/evidence/tc-4101-worktrees.json" "$RUN_DIR/evidence/tc-4101-quiet-at.txt"` prints `True`)  
**And** the next pass changed nothing and wrote no second version (verify: `diff "$RUN_DIR/evidence/tc-4101-archive-after.txt" "$RUN_DIR/evidence/tc-4101-archive-quiet.txt" > /dev/null; echo $?` prints `0`, and `python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2])); print(a == b)' "$RUN_DIR/evidence/tc-4101-worktrees.json" "$RUN_DIR/evidence/tc-4101-quiet.json"` prints `True`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
