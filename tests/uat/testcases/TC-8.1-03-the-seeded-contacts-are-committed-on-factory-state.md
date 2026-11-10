# TC-8.1-03: The seeded contacts are committed on `factory/state`

Proves Story 8.1 acceptance criterion 4 (`epics.md:2062-2063`, FR-41) on a real court: the seeded
`.factory/contacts.json` is committed on `factory/state` by the runner's `loop`, like every other `.factory/`
record, so the file survives outside the working tree and the User can read it later.

**Status**: NOT RUN — runnable on the VM after TC-8.1-02, in the same court

**Host / environment**: the VM `factory-lab`, headless. The court TC-8.1-02 restarted: five sessions, the
topped-up file, the real runner and its 60 s `loop`. The case reads the state worktree and `git` only; no Agent
is typed into and no new `start` runs.

**Harness gate**: Control YES — the agent runs the real runner and waits on its real `loop` tick. Observation
YES — it reads the commit in the state worktree and the file the commit holds, never the product's own report.

## Preconditions

- [ ] TC-8.1-02 PASSED in this run folder, and its court still runs (verify:
  `"$FACTORY_HOME/bin/celestia" status` starts `Running.`)  
- [ ] `$STATE/.factory/contacts.json` holds the five lists (verify:
  `python3 -c 'import json,sys;print(sorted(json.load(open(sys.argv[1]))["may_message"]))' "$STATE/.factory/contacts.json"`
  prints the five fixed ids)  
- [ ] The state worktree is on `factory/state` (verify:
  `git -C "$STATE" rev-parse --abbrev-ref HEAD` prints `factory/state`)  

---

### TC-8.1-03: The seeded file lands in a `state:` commit

**Priority**: High
**Design Ref**: `epics.md:2062-2063` (Story 8.1 AC 4); `ARCHITECTURE-SPINE.md` AD-5 (archive and the single
committer on `factory/state`); `designs/02-factory-records/README.md`; `modules/publishing/usecases/commit_state_usecase.py`

**Given** the restarted court with the seeded file  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export STATE="$FACTORY_HOME/gate/state"
mkdir -p "$RUN_DIR/evidence"
test -f "$STATE/.factory/contacts.json"
```  
**When** the runner's `loop` commits the state worktree  
```bash
# The loop runs every 60 s. `git log` exits 0 with no output when no commit names the path, so the wait
# must ask for both facts: a commit that names the file, and a working copy equal to `HEAD`.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- sh -c \
  'git -C "$1" log --format=%H -n 1 -- .factory/contacts.json | grep -q . &&
   test -z "$(git -C "$1" status --porcelain -- .factory/contacts.json)"' _ "$STATE"
SHA="$(git -C "$STATE" log --format=%H -n 1 -- .factory/contacts.json)"
git -C "$STATE" log --format='%H %s' -n 3 -- .factory/contacts.json \
  | tee "$RUN_DIR/evidence/tc-8103-state-log.txt"
git -C "$STATE" show "$SHA:.factory/contacts.json" > "$RUN_DIR/evidence/tc-8103-state-show.json"
git -C "$STATE" show --stat --format='%H %s' "$SHA" > "$RUN_DIR/evidence/tc-8103-state-stat.txt"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8103-working.json"

python3 - "$RUN_DIR/evidence" "$SHA" > "$RUN_DIR/evidence/tc-8103-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence, sha = Path(sys.argv[1]), sys.argv[2]
subject = (evidence / "tc-8103-state-log.txt").read_text(encoding="utf-8").splitlines()[0].split(" ", 1)[1]
committed = json.loads((evidence / "tc-8103-state-show.json").read_text(encoding="utf-8"))
working = json.loads((evidence / "tc-8103-working.json").read_text(encoding="utf-8"))
roles = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
checks = {
    "commit-subject": subject.startswith("state: "),
    "commit-names-the-file": ".factory/contacts.json" in (evidence / "tc-8103-state-stat.txt").read_text(encoding="utf-8"),
    "committed-five-lists": sorted(committed["may_message"]) == sorted(roles),
    "committed-by-runner": committed["updated_by"] == "runner",
    "same-as-working": committed == working,
}
print("sha", sha)
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
cat "$RUN_DIR/evidence/tc-8103-checks.txt"
```  
**Then** one commit on `factory/state` names the file, and its subject starts `state: `  
(verify: `tc-8103-checks.txt` prints `commit-subject True` and `commit-names-the-file True`)  
**And** the committed file holds the five lists and says the runner wrote it  
(verify: `tc-8103-checks.txt` prints `committed-five-lists True` and `committed-by-runner True`)  
**And** the committed copy is the working copy AD-5's archive and commit must hold  
(verify: `tc-8103-checks.txt` prints `same-as-working True`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8103-checks.txt"` prints `1`)  

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
```
