# TC-4.10-02: A shared Agent lists the Lab worktrees, and a Lab Agent is refused `CF201`

Proves Story 4.10 acceptance criterion 2 (`epics.md:1435-1436`, AD-2 `:139`, AD-8 `:288`,
`03-ingress-api/rpc/agent.worktree.list.md`): a shared Agent's `celestia worktree list` answers every Lab
entry `worktrees.json` holds, with `parked: true` on the parked Story and no `parked` on the running one,
and the same call from a Lab Agent is refused `CF201` with no entry data.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, two Lab worktrees cloned from the stand-in origin, and two shells: one registered as the
PO Agent and one as `lab-1-dev`. Each shell stands in for its Agent pane the way TC-2.1-02 binds a shell:
the runner reads the Role from the registry, not from the pane. No real GitHub, keychain, product repo or
User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.10-02: the PO reads both entries, the Dev is refused `CF201`

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.worktree.list.md` (output and the `CF201` row); AD-2 `:139`
(identity bound by the runner); AD-8 `:288` (Lab Agents read only their own Lab);
`01-project-structure/error-codes.md` `CF201`; `modules/story/usecases/list_worktrees_usecase.py`;
`epics.md` Story 4.10

**Given** a fresh harness home holding one running and one parked Lab worktree  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4102-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4102-harness.txt"
. "$HARNESS/env.sh"
RUNNING="$FACTORY_HOME/work/lab-1/story-4-10"
PARKED="$FACTORY_HOME/work/lab-1/story-4-9"
git clone --quiet "$UAT_ORIGIN" "$RUNNING"
git -C "$RUNNING" switch --quiet -c story/4-10-see-lab-work
git clone --quiet "$UAT_ORIGIN" "$PARKED"
git -C "$PARKED" switch --quiet -c story/4-9-park
python3 - "$FACTORY_HOME" "$RUNNING" "$PARKED" <<'PY'
import json, pathlib, subprocess, sys
home, running, parked = (pathlib.Path(arg) for arg in sys.argv[1:])
def entry(path, branch, story):
    head = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    return {"path": str(path), "kind": "story", "owner": "lab-1-dev", "lab_id": "lab-1",
            "story_id": story, "branch": branch, "head": head, "dirty": False}
entries = [entry(running, "story/4-10-see-lab-work", "4-10"),
           {**entry(parked, "story/4-9-park", "4-9"), "parked": True}]
worktrees = home / "gate/state/.factory/worktrees.json"
worktrees.parent.mkdir(parents=True, exist_ok=True)
worktrees.write_text(json.dumps({"updated_at": "2026-11-04T08:00:00Z", "worktrees": entries}),
                     encoding="utf-8")
print("seeded", [other["story_id"] for other in entries])
PY
grep -qx 'worktrees.json' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'worktrees.json' >> "$FACTORY_HOME/registry/write-journal.txt"
cp "$FACTORY_HOME/gate/state/.factory/worktrees.json" "$RUN_DIR/evidence/tc-4102-seeded.json"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4102-harness.txt"` prints `3`)  
**And** the seed holds two entries, the parked Story marked (verify: `python3 -c 'import json,sys; w=json.load(open(sys.argv[1]))["worktrees"]; print(len(w), [e["story_id"] for e in w if e.get("parked")])' "$RUN_DIR/evidence/tc-4102-seeded.json"` prints `2 ['4-9']`)  

**When** the PO shell and the `lab-1-dev` shell each run `celestia worktree list`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
sh -c '
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" po po "Nahida"
  celestia worktree list > "$RUN_DIR/evidence/tc-4102-po.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-4102-po.json"
'
sh -c '
  SESSION_PID=$$ python3 "$HARNESS/write-session.py" lab-1-dev dev "Kaveh" 4-10
  celestia worktree list > "$RUN_DIR/evidence/tc-4102-dev.json" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-4102-dev.json"
'
cat "$RUN_DIR/evidence/tc-4102-po.json" "$RUN_DIR/evidence/tc-4102-dev.json"
```
**Then** the PO answered `ok` with both entries and exited 0 (verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline()); print(d["status"], len(d["data"]["worktrees"]))' "$RUN_DIR/evidence/tc-4102-po.json"` prints `ok 2`, and `tail -1 "$RUN_DIR/evidence/tc-4102-po.json"` prints `exit=0`)  
**And** each entry carries the contract fields and the Lab (verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline()); w=d["data"]["worktrees"]; fields={"path","owner","lab_id","story_id","branch","head","dirty"}; print(sorted({e["lab_id"] for e in w}), all(fields <= set(e) for e in w))' "$RUN_DIR/evidence/tc-4102-po.json"` prints `['lab-1'] True`)  
**And** the parked Story answers `parked: true` and the running one omits it (verify: `python3 -c 'import json,sys; w=json.loads(open(sys.argv[1]).readline())["data"]["worktrees"]; print([e.get("parked") for e in w if e["story_id"]=="4-9"], [e.get("parked") for e in w if e["story_id"]=="4-10"])' "$RUN_DIR/evidence/tc-4102-po.json"` prints `[True] [None]`)  
**And** the Dev was refused `CF201` and exited 3 (verify: `head -1 "$RUN_DIR/evidence/tc-4102-dev.json"` prints `{"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}`, and `tail -1` prints `exit=3`)  
**And** the refusal carried no entry data (verify: `grep -c '"worktrees"' "$RUN_DIR/evidence/tc-4102-dev.json"` prints `0`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
