# TC-8.3-03: An unwritable `path` is refused `CF101`, and no PR opens

Proves Story 8.3 acceptance criterion 3 (`epics.md:2102-2103`, FR-42) on a real court: a plan whose one
work unit names a `path` outside AD-23's Plan row is refused `CF101` by `celestia pr open`, the message names
that `path`, and GitHub holds no PR for the branch. The PO corrects the plan instead of asking the User
again. A runner without the check opens the PR; this case fails on that runner.

**Status**: NOT RUN — runnable on the VM after TC-8.3-02, in the same court

**Host / environment**: the court TC-8.3-02 left running. The agent makes a fixture branch in the PO's own
worktree from `origin/staging`, commits a plan that names `src/uat-spec.md`, pushes the branch, and runs
`celestia pr open` from the PO's own pane through a script, so the runner binds the caller to the PO's
session by its process chain. The real `celestia` CLI, the private tmux server and the real GitHub App. The
branch is pushed because `pr open` checks the pushed tip, the tree the PR head would carry; cleanup deletes
the branch both locally and remotely.

**Harness gate**: Control YES — the agent writes and commits the fixture plan in the PO's worktree and runs
the real `celestia pr open` from the PO's pane. Observation YES — it reads the CLI's own answer object from
the runner socket, the exit code, and `gh pr list`, never the product's own report.

## Preconditions

- [ ] TC-8.3-02 PASSED in this run folder, and its court still runs (verify:
  `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8302-checks.txt"` prints `1`)  
- [ ] The PO's worktree is clean, so the fixture branch can be created (verify:
  `test -z "$(git -C "$FACTORY_HOME/work/po" status --porcelain)"` exits 0)  
- [ ] No branch named `plan/uat-bad-path` exists locally, from an earlier run (verify:
  `! git -C "$FACTORY_HOME/work/po" rev-parse --verify --quiet refs/heads/plan/uat-bad-path` exits 0; if it
  fails, delete that branch before the run)  

---

### TC-8.3-03: `celestia pr open` refuses the path and opens nothing

**Priority**: Critical
**Design Ref**: `epics.md:2102-2103` (Story 8.3 AC 3, FR-42); `ARCHITECTURE-SPINE.md` AD-23 "Plan" row;
`01-project-structure/error-codes.md` `CF101`; `shared/domain/rules/plan_pr_only.py`;
`modules/github_writes/usecases/open_pr_usecase.py` `_refuse_unwritable_paths`

**Given** the court from TC-8.3-02 and a plan branch whose unit names an unwritable path  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export WORKTREE="$FACTORY_HOME/work/po"
mkdir -p "$RUN_DIR/evidence"

zsh -lic "gh pr list --state all --limit 100 --json number,headRefName,state" \
  > "$RUN_DIR/evidence/tc-8303-prs-before.json"

# The fixture plan: one quick unit whose `path` is outside AD-23's Plan row. The branch starts at
# `origin/staging`, so the unit is affected and the writable-path rule refuses it first, before the
# head-absence rule would.
git -C "$WORKTREE" fetch origin >/dev/null 2>&1
git -C "$WORKTREE" rev-parse --abbrev-ref HEAD > "$RUN_DIR/evidence/tc-8303-previous-branch.txt"
git -C "$WORKTREE" switch -c plan/uat-bad-path origin/staging
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
cat > "$WORKTREE/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: spec-uat-bad-path
    flow: quick
    path: src/uat-spec.md
    reason: The UAT fixture for a path a Plan PR cannot carry.
stories: []
YAML
git -C "$WORKTREE" add -A
git -C "$WORKTREE" -c user.name="UAT" -c user.email="uat@example.invalid" \
  commit -m "plan: a unit path the PR cannot carry"
# `pr open` reads the pushed tip, so the branch has to be on the remote; a local-only branch would be
# refused for the missing plan before the path rule is reached. The guest needs a login shell for `gh`'s
# credential helper, as TC-8.2-03 does.
zsh -lic "git -C $WORKTREE -c credential.helper= -c credential.helper='!gh auth git-credential' push -q -u origin plan/uat-bad-path"
git -C "$WORKTREE" rev-parse HEAD > "$RUN_DIR/evidence/tc-8303-head.txt"
```  
**When** the PO runs `celestia pr open` for that branch from its own pane  
```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT CELESTIA WORKTREE
cd "$PRODUCT_ROOT"

# The request the PO would send. The unit names `src/uat-spec.md`, which no Plan PR may carry.
cat > "$RUN_DIR/evidence/tc-8303-request.json" <<'JSON'
{
  "request_id": "po:pr:uat-bad-path",
  "kind": "plan",
  "branch": "plan/uat-bad-path",
  "title": "UAT: a unit path a Plan PR cannot carry",
  "summary": "The Blueprint asks for a password reset link.",
  "body": "- The Blueprint names no currency for the budget."
}
JSON

# The script runs inside the PO's pane, so the runner binds the caller to the PO's session by the process
# chain. The answer is the runner's own object on stdout, and the exit code is kept beside it.
cat > "$RUN_DIR/evidence/tc-8303-open.sh" <<SH
#!/bin/sh
set -u
cd "$WORKTREE"
"$CELESTIA" pr open < "$RUN_DIR/evidence/tc-8303-request.json" \\
  > "$RUN_DIR/evidence/tc-8303-answer.json" 2>&1
echo \$? > "$RUN_DIR/evidence/tc-8303-exit.txt"
SH
chmod +x "$RUN_DIR/evidence/tc-8303-open.sh"

PO_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "po"))' \
  "$FACTORY_HOME/registry/sessions.json")"
export PO_PANE

# In a Claude Code pane a line that starts with `!` runs as a shell command in that pane's own session.
# `-l` sends the line literally; without it tmux reads the words as key names and nothing runs.
tmux -L celestia send-keys -l -t "$PO_PANE" "! sh $RUN_DIR/evidence/tc-8303-open.sh"
tmux -L celestia send-keys -t "$PO_PANE" Enter

# Wait on the exit file the script writes, not on a guessed delay.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 10 -- \
  test -s "$RUN_DIR/evidence/tc-8303-exit.txt"

tmux -L celestia capture-pane -p -S -80 -t "$PO_PANE" > "$RUN_DIR/evidence/tc-8303-pane.txt"
zsh -lic "gh pr list --state all --limit 100 --json number,headRefName,state" \
  > "$RUN_DIR/evidence/tc-8303-prs.json"

# The branch is a fixture in the PO's worktree: the court goes back to the branch it held before the run.
git -C "$WORKTREE" switch "$(cat "$RUN_DIR/evidence/tc-8303-previous-branch.txt")"

# One verdict per check, from the runner's answer, the exit code and GitHub.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8303-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
answer = json.loads((evidence / "tc-8303-answer.json").read_text(encoding="utf-8"))
exit_code = (evidence / "tc-8303-exit.txt").read_text(encoding="utf-8").strip()
prs = json.loads((evidence / "tc-8303-prs.json").read_text(encoding="utf-8"))
baseline = json.loads((evidence / "tc-8303-prs-before.json").read_text(encoding="utf-8"))
known = {pr["number"] for pr in baseline}
fixture = [
    pr for pr in prs if pr["headRefName"] == "plan/uat-bad-path" and pr["number"] not in known
]
checks = {
    "cf101": answer.get("code") == "CF101",
    "names-path": "src/uat-spec.md" in answer.get("message", ""),
    "no-pr": fixture == [],
    "exit-2": exit_code == "2",
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
```  
**Then** `celestia pr open` answers `CF101`  
(verify: `tc-8303-checks.txt` prints `cf101 True`, and `tc-8303-answer.json` prints `"code": "CF101"`)  
**And** the message names the `path` the plan can not carry  
(verify: `tc-8303-checks.txt` prints `names-path True`, and `tc-8303-answer.json` prints `src/uat-spec.md`
in its `message`)  
**And** GitHub holds no PR for that branch, at the baseline or after the call  
(verify: `tc-8303-checks.txt` prints `no-pr True`, and `tc-8303-prs.json` lists no `plan/uat-bad-path`)  
**And** the CLI exits `2`, the `invalid` status `CF101` carries  
(verify: `tc-8303-checks.txt` prints `exit-2 True`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8303-checks.txt"` prints `1`)  

**Cleanup**:
```bash
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export WORKTREE="$FACTORY_HOME/work/po"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
STATE="$FACTORY_HOME/gate/state"

git -C "$WORKTREE" switch "$(cat "$RUN_DIR/evidence/tc-8303-previous-branch.txt" 2>/dev/null || echo staging)" \
  >/dev/null 2>&1 || true
git -C "$WORKTREE" branch -D plan/uat-bad-path >/dev/null 2>&1 || true
zsh -lic "git -C $WORKTREE -c credential.helper='!gh auth git-credential' push -q origin --delete plan/uat-bad-path" \
  >/dev/null 2>&1 || true
"$FACTORY_HOME/bin/celestia" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
pkill -f "runner_app.py --home $FACTORY_HOME" 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
rm -rf "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
rm -rf "$FACTORY_HOME/registry/locks" "$FACTORY_HOME/registry/doorbell" "$FACTORY_HOME/registry/env"
rm -f "$FACTORY_HOME/registry/sessions.json" "$FACTORY_HOME/registry/stop.json" \
  "$FACTORY_HOME/registry/write-journal.txt" "$FACTORY_HOME/registry/meter.json"
# `registry/runtime.json` stays: a court reset that deletes it makes `celestia start` reuse a runner from
# another tree (`current-situation-epic-8.md`, the launchd note; TC-8.1-01 keeps it for the same reason).
```

The fixture plan reached only the `plan/uat-bad-path` branch, never `staging`; the branch is deleted both
locally and remotely. The Plan PR TC-8.3-02 opened stays on GitHub for the User to merge or close: this
Story does not merge a plan for them.
