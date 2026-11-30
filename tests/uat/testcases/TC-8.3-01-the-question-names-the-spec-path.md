# TC-8.3-01: The question names the spec path and the `bmad-spec` source

Proves Story 8.3 acceptance criterion 1 (`epics.md:2095-2097`, FR-42) on a real court: with BMAD not
installed in the product repo, the PO's question names each work unit's `path` and says where `bmad-spec`
comes from, before the User answers, and no Plan PR exists yet. The old skill said "run the `bmad-spec`
skill" with no fallback, so the question could name no spec at all; this case fails on that skill.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run after the Story is merged and the
product repo's `origin/main` and `origin/staging` carry the new PO skill

**Host / environment**: the VM `factory-lab`, booted headless (`tart-box start`). The guest checkout
`$PROJECT_ROOT` and the product repo `$PRODUCT_ROOT` hold this Story's code, `$PRODUCT_ROOT/.factory-runtime`
is the deploy every session runs, and `$PRODUCT_ROOT/.claude/skills/` carries this Story's PO skill and no
`bmad-spec`. The real `celestia` CLI, the Factory's private tmux server `-L celestia`, the real GitHub App,
the real keychain and five real Claude Code sessions. One `start` spends the day's Claude budget.

**Harness gate**: Control YES — the agent types `Plan the Blueprint.` into the PO's own pane and runs the
real `celestia start`. Observation YES — it reads the PO's own transcript and the real PR list from `gh`,
never the product's own report.

## Preconditions

- [ ] The VM is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout and `RUN_DIR` names this run's folder with an `evidence/`
  folder (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The product repo's checked-out skill carries this Story's order (verify:
  `git -C "$PRODUCT_ROOT" show HEAD:.claude/skills/factory-po/SKILL.md | grep -c "its \`path\` and where \`bmad-spec\` comes from"`
  prints `1`)  
- [ ] `PRE_PLAN` names the commit before the last Plan PR merged (`1c80add` on the guest), and the case resets `staging` to it and re-applies the skill
- [ ] The product repo's `staging` carries the same skill, because the PO works from `origin/staging`
  (verify: `git -C "$PRODUCT_ROOT" show origin/staging:.claude/skills/factory-po/SKILL.md | grep -c "its \`path\` and where \`bmad-spec\` comes from"`
  prints `1`; if it prints `0`, push the skill and fetch before the run)  
- [ ] BMAD is not installed in the product repo, which is the condition this case proves (verify:
  `test ! -d "$PRODUCT_ROOT/.claude/skills/bmad-spec"` exits 0)  

---

### TC-8.3-01: The question names the path and the source, and no Plan PR exists

**Priority**: Critical
**Design Ref**: `epics.md:2095-2097` (Story 8.3 AC 1, FR-42); `ARCHITECTURE-SPINE.md` AD-16, AD-22;
`designs/06-data-modeling/README.md:54` (`bmad-spec` writes the quick flow's `SPEC.md`);
`skills/factory-po/SKILL.md` `### Quick flow` and `### The User's approval of the plan`

**Given** a fresh court with no state worktree, no Plan PR and no `split` record  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export BLUEPRINT="$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"

# Reset the court as TC-8.1-01 does, so every count starts from zero. `registry/runtime.json` stays: a
# launchd plist pins the tree it booted with, and `celestia start` reloads the job only when the running
# runner answers another tree than that record names.
"$CELESTIA" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
pkill -f "runner_app.py --home $FACTORY_HOME" 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
git -C "$FACTORY_HOME/gate" -c credential.helper="!gh auth git-credential" \
  push origin --delete factory/state >/dev/null 2>&1 || true
rm -rf "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
rm -rf "$FACTORY_HOME/registry/locks" "$FACTORY_HOME/registry/doorbell" "$FACTORY_HOME/registry/env"
rm -f "$FACTORY_HOME/registry/sessions.json" "$FACTORY_HOME/registry/stop.json" \
  "$FACTORY_HOME/registry/write-journal.txt" "$FACTORY_HOME/registry/meter.json"

# A court plans only when the product has no approved plan. Reset `staging` to the commit before the last
# Plan PR merged and force-push it: this is the guest scratch repo, and this reset is the case's Given.
PRE_PLAN="${PRE_PLAN:?export PRE_PLAN to the commit before the last Plan PR merged}"
export PRE_PLAN
zsh -lic "git -C $PRODUCT_ROOT fetch origin --quiet"
git -C "$PRODUCT_ROOT" checkout -q -B staging "$PRE_PLAN"
# The pre-plan commit predates this Story's skill: put the skill under test back on top of it.
rsync -a --delete "$PROJECT_ROOT/skills/" "$PRODUCT_ROOT/.claude/skills/"
git -C "$PRODUCT_ROOT" add -A .claude/skills
git -C "$PRODUCT_ROOT" -c user.name=uat -c user.email=uat@example.invalid \
  commit -q -m "chore: deploy the plan spec skill" 2>/dev/null || true
zsh -lic "git -C $PRODUCT_ROOT -c credential.helper= -c credential.helper='!gh auth git-credential' \
  push -q -f origin staging"
git -C "$PRODUCT_ROOT" fetch origin --quiet
git -C "$PRODUCT_ROOT" checkout -q -B staging origin/staging

# The court holds no answer before the case starts.
test ! -e "$STATE/.factory/decisions.jsonl"
zsh -lic "gh pr list --state all --limit 100 --json number,headRefName,state" \
  > "$RUN_DIR/evidence/tc-8301-prs-before.json"
```  
**When** the User asks for the plan in the PO's own pane  
```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT BLUEPRINT STATE CELESTIA
cd "$PRODUCT_ROOT"
"$CELESTIA" start "$BLUEPRINT" 2>&1 | tee "$RUN_DIR/evidence/tc-8301-start.txt"

# The PO loads its skill from its own worktree at `origin/staging`. Prove that worktree holds this Story
# before the question is judged, so a stale skill is a setup failure and not a product failure.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- test -d "$FACTORY_HOME/work/po/.claude/skills"
git -C "$FACTORY_HOME/work/po" show HEAD:.claude/skills/factory-po/SKILL.md \
  | grep -c "its \`path\` and where \`bmad-spec\` comes from" \
  > "$RUN_DIR/evidence/tc-8301-skill-count.txt"
test "$(cat "$RUN_DIR/evidence/tc-8301-skill-count.txt")" = 1

PO_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "po"))' \
  "$FACTORY_HOME/registry/sessions.json")"
export PO_PANE

# A line typed during the boot turn queues behind it; wait until the PO is `idle`, so the line runs now.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- python3 -c \
  'import json,sys; sys.exit(0 if any(s["agent_id"] == "po" and s["status"] == "idle" for s in json.load(open(sys.argv[1]))["sessions"]) else 1)' \
  "$FACTORY_HOME/registry/sessions.json"

# `-l` sends the line literally; without it tmux reads the words as key names.
tmux -L celestia send-keys -l -t "$PO_PANE" "Plan the Blueprint."
tmux -L celestia send-keys -t "$PO_PANE" Enter

# Wait on the question itself: one captured line ends with `?`. No sleep and no guessed delay.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 10 -- sh -c \
  "tmux -L celestia capture-pane -p -S -60 -t $PO_PANE | grep -q '?\$'"
tmux -L celestia capture-pane -p -S -200 -t "$PO_PANE" > "$RUN_DIR/evidence/tc-8301-pane.txt"

# The pane scrolls a long question out of a 200-line window within minutes; the PO's own transcript for
# this run's session keeps it. The transcript is the observation; the pane capture is kept beside it.
python3 - "$FACTORY_HOME/registry/sessions.json" "$FACTORY_HOME/claude/projects" \
  "$RUN_DIR/evidence/tc-8301-question.txt" <<'PY'
import json, sys
from pathlib import Path

sessions = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["sessions"]
po = next(row["session_id"] for row in sessions if row["agent_id"] == "po")
root = Path(sys.argv[2])
texts = []
for path in sorted(root.glob(f"*/{po}.jsonl")):
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if row.get("type") != "assistant":
            continue
        content = (row.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                texts.append(part.get("text", ""))
Path(sys.argv[3]).write_text("\n".join(texts), encoding="utf-8")
print("transcript", len(texts), "texts")
PY

# The absence: no Plan PR on GitHub beyond the baseline an earlier run left.
zsh -lic "gh pr list --state all --limit 100 --json number,headRefName,state" \
  > "$RUN_DIR/evidence/tc-8301-prs.json"

# One verdict per check, from the run's own files.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8301-checks.txt" <<'PY'
import json, re, sys
from pathlib import Path

evidence = Path(sys.argv[1])
question = (evidence / "tc-8301-question.txt").read_text(encoding="utf-8")
prs = json.loads((evidence / "tc-8301-prs.json").read_text(encoding="utf-8"))
baseline = json.loads((evidence / "tc-8301-prs-before.json").read_text(encoding="utf-8"))
known = {pr["number"] for pr in baseline if pr["headRefName"].startswith("plan/")}
plan_prs = [pr for pr in prs if pr["headRefName"].startswith("plan/") and pr["number"] not in known]
lowered = question.lower()
checks = {
    "names-spec-path": re.search(r"\.ai-aftifacts/specs/spec-[a-z0-9-]+/SPEC\.md", question)
    is not None,
    "names-bmad-source": "bmad-spec" in question
    and ("not installed" in lowered or ".claude/skills/bmad-spec" in question),
    "no-plan-pr": plan_prs == [],
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
```  
**Then** the PO's question names a spec `path` it will write, before the User answers  
(verify: `tc-8301-checks.txt` prints `names-spec-path True`)  
**And** the question says where `bmad-spec` comes from, and that BMAD is not installed in this repo  
(verify: `tc-8301-checks.txt` prints `names-bmad-source True`)  
**And** no Plan PR exists, so nothing was written before the answer  
(verify: `tc-8301-checks.txt` prints `no-plan-pr True`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8301-checks.txt"` prints `1`)  

**Cleanup**: none beyond the evidence. The court keeps running because TC-8.3-02 answers the same question
in this run folder, and TC-8.3-03's cleanup stops the Factory and removes the state worktree. No Plan PR
exists to close, and `tc-8301-prs-before.json` records the baseline.
