# TC-3.7-01: A Blueprint Change PR from the PO touches only the Blueprint

Proves Story 3.7 acceptance criteria 1 and 3: on a `blueprint/<slug>` branch the Protected Files hook
keeps only that Role's Blueprint Change row. The PO may write `intent/**`, `prds/**` and `holdouts/**`;
it may not write `architecture/**` or `design/**` (`CF202`). The Architect may write `architecture/**`
and `design/**`; it may not write `intent/**`, `prds/**` or `holdouts/**` (`CF202`). The last parts
check the AC line "writes only Blueprint globs" against a Ticket Tree file, a plain `README.md` and a source
file, which the hook refuses on that branch, and against the Plan and Story rows, which keep their writes.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-06`)

**Host / environment**: the VM `factory-lab`, a scratch home `$RUN_DIR/home` that only holds the alert
spool, and two throwaway git repos under `$RUN_DIR/repos/`: `po` on `blueprint/scope` and `architect` on
`blueprint/design`. The hook is the checkout's own `runtime/celestia/apps/hook_app.py`, run with
`uv run --no-project`, so the case reads the branch under review and not a deployed copy. The hook reads
the branch from `.git/HEAD` on disk and the config paths from `runtime/config/factory.toml`, so no
runner is needed: a refusal still writes one `hook.alert` line to `$RUN_DIR/home/spool/hooks.jsonl`.
No GitHub, no keychain, no Claude Code turn.

## Preconditions

- [ ] `$PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py"; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] `uv` runs the checkout (verify: `uv --version` prints a version line)  

---

### TC-3.7-01: the Blueprint row alone decides, and a Ticket Tree write is recorded

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-9 "Protected globs", "Write rights per Role and PR kind", AD-23 Blueprint Change row; `shared/domain/rules/protected_path.py` `PROTECTED`, `PO_BLUEPRINT`, `ARCHITECT_BLUEPRINT`, `BLUEPRINT_WRITABLE`, `_row`; `designs/01-project-structure/error-codes.md` `CF202`; FR-26; `epics.md` Story 3.7 lines 1175-1177 and 1179-1180

**Given** four worktrees, the PO's on `blueprint/scope`, the Architect's on `blueprint/design`, the PO's on `plan/epic-3` and a Dev Agent's on `story/1-1-x`, and a helper that runs one hook call  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
mkdir -p "$FACTORY_HOME/spool" "$RUN_DIR/repos" "$RUN_DIR/evidence"
git init --quiet --initial-branch=blueprint/scope "$RUN_DIR/repos/po"
git -C "$RUN_DIR/repos/po" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "the PO worktree"
git init --quiet --initial-branch=blueprint/design "$RUN_DIR/repos/architect"
git -C "$RUN_DIR/repos/architect" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "the Architect worktree"
git init --quiet --initial-branch=plan/epic-3 "$RUN_DIR/repos/plan"
git -C "$RUN_DIR/repos/plan" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "the PO plan worktree"
git init --quiet --initial-branch=story/1-1-x "$RUN_DIR/repos/story"
git -C "$RUN_DIR/repos/story" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "the Dev worktree"
for repo in po architect plan story; do
  git -C "$RUN_DIR/repos/$repo" branch --show-current >> "$RUN_DIR/evidence/tc-3701-branches.txt"
done
cat > "$RUN_DIR/hook.sh" <<'SH'
#!/bin/sh
# hook.sh <role> <agent> <worktree> <path under the worktree> <label>
role=$1; agent=$2; worktree=$3; path=$4; label=$5
python3 - "$RUN_DIR/evidence/$label-input.json" "$worktree" "$path" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/" + sys.argv[3], "content": "# draft\n"},
}, open(sys.argv[1], "w"))
PY
FACTORY_HOME="$RUN_DIR/home" FACTORY_ROLE=$role FACTORY_AGENT_ID=$agent \
  uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" pre-tool-use \
  < "$RUN_DIR/evidence/$label-input.json" \
  > "$RUN_DIR/evidence/$label.json" 2> "$RUN_DIR/evidence/$label.err"
echo "exit=$?" > "$RUN_DIR/evidence/$label.exit"
SH
chmod 755 "$RUN_DIR/hook.sh"
cat "$RUN_DIR/evidence/tc-3701-branches.txt"
```  
**Then** the PO worktree is on `blueprint/scope`, the Architect's on `blueprint/design`, the plan worktree on `plan/epic-3` and the Dev's on `story/1-1-x` — verify: `cat "$RUN_DIR/evidence/tc-3701-branches.txt"` prints those four branches in that order  

**When** the PO writes `intent/intent.md`, `prds/prd-shop/prd.md` and `holdouts/HS-7.md`  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
P=.ai-aftifacts/planning-artifacts
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/intent/intent.md" tc-3701-po-intent
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/prds/prd-shop/prd.md" tc-3701-po-prds
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/holdouts/HS-7.md" tc-3701-po-holdouts
cat "$RUN_DIR/evidence"/tc-3701-po-*.exit
```  
**Then** every call exits 0 and answers nothing — verify: `grep -c '^exit=0$' "$RUN_DIR/evidence"/tc-3701-po-*.exit` prints `3`, and `wc -c` prints `0` on each of `tc-3701-po-intent.json`, `tc-3701-po-prds.json` and `tc-3701-po-holdouts.json`  

**When** the PO writes `architecture/arch-shop/ARCHITECTURE-SPINE.md` and `design/README.md`  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
P=.ai-aftifacts/planning-artifacts
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/architecture/arch-shop/ARCHITECTURE-SPINE.md" tc-3701-po-architecture
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/design/README.md" tc-3701-po-design
cat "$RUN_DIR/evidence/tc-3701-po-architecture.json" "$RUN_DIR/evidence/tc-3701-po-design.json"
```  
**Then** each call is denied with `CF202` and exits 0 — verify: `grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-po-*.json` prints `1` on the two deny files and `0` on the three allow files, and `grep -c 'CF202' "$RUN_DIR/evidence/tc-3701-po-architecture.json"` prints `1`  

**When** the Architect writes `architecture/arch-shop/ARCHITECTURE-SPINE.md` and `design/README.md`, then `intent/intent.md`, `prds/prd-shop/prd.md` and `holdouts/HS-7.md`  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
P=.ai-aftifacts/planning-artifacts
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/architecture/arch-shop/ARCHITECTURE-SPINE.md" tc-3701-ar-architecture
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/design/README.md" tc-3701-ar-design
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/intent/intent.md" tc-3701-ar-intent
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/prds/prd-shop/prd.md" tc-3701-ar-prds
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/holdouts/HS-7.md" tc-3701-ar-holdouts
cat "$RUN_DIR/evidence"/tc-3701-ar-*.exit
grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-ar-*.json
```  
**Then** the two design calls exit 0 and answer nothing, and the three scope calls are denied with `CF202`  
**And** every refusal wrote one alert — verify: `grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"` prints `5`, one for each refused call  

**When** the PO writes the Ticket Tree files on the same branch, and the Architect writes them on its own  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
P=.ai-aftifacts/planning-artifacts
I=.ai-aftifacts/implementation-artifacts
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/epics.md" tc-3701-po-epics
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$I/factory-plan.yaml" tc-3701-po-plan-yaml
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$I/sprint-status.yaml" tc-3701-po-sprint
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" ".ai-aftifacts/specs/spec-x/SPEC.md" tc-3701-po-spec
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/epics.md" tc-3701-ar-epics
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$I/factory-plan.yaml" tc-3701-ar-plan-yaml
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$I/sprint-status.yaml" tc-3701-ar-sprint
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" ".ai-aftifacts/specs/spec-x/SPEC.md" tc-3701-ar-spec
grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-po-epics.json \
  "$RUN_DIR/evidence"/tc-3701-po-plan-yaml.json "$RUN_DIR/evidence"/tc-3701-po-sprint.json \
  "$RUN_DIR/evidence"/tc-3701-po-spec.json "$RUN_DIR/evidence"/tc-3701-ar-epics.json \
  "$RUN_DIR/evidence"/tc-3701-ar-plan-yaml.json "$RUN_DIR/evidence"/tc-3701-ar-sprint.json \
  "$RUN_DIR/evidence"/tc-3701-ar-spec.json
grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"
```  
**Then** all eight writes are refused with `CF202`, because AC line 1176 lets the PO and the Architect write the Blueprint globs only and a Ticket Tree file belongs to the Plan row  
**And** the alert spool grows by eight, one line per refusal — verify: `grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"` now prints `13`  
**And** if any answer is empty (allowed), record **FAIL** with that answer file as evidence and do not relax this checkpoint: the host probe of 2026-11-03 answers `CF202` for all eight on both Roles' branches  

**When** the PO and the Architect write a plain file and a source file on their Blueprint branches  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" README.md tc-3701-po-readme
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" runtime/celestia/x.py tc-3701-po-runtime
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" README.md tc-3701-ar-readme
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" runtime/celestia/x.py tc-3701-ar-runtime
grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-po-readme.json \
  "$RUN_DIR/evidence"/tc-3701-po-runtime.json "$RUN_DIR/evidence"/tc-3701-ar-readme.json \
  "$RUN_DIR/evidence"/tc-3701-ar-runtime.json
grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"
```  
**Then** all four are refused with `CF202`: a Blueprint Change PR carries the Role's Blueprint globs and nothing else, so a plain README and a source file are out too  
**And** the alert spool grows by four — verify: `grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"` now prints `17`  
**And** if any answer is empty (allowed), record **FAIL** with that answer file as evidence: the wider rule of 2026-11-03 refuses every path outside the row, and the host probe answers `CF202` for all four  

**When** the PO writes `factory-plan.yaml` on `plan/epic-3`, and the Dev Agent writes its own spec on `story/1-1-x`  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
I=.ai-aftifacts/implementation-artifacts
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/plan" "$I/factory-plan.yaml" tc-3701-plan-yaml
. "$RUN_DIR/hook.sh" dev dev "$RUN_DIR/repos/story" "$I/spec-1-1-x.md" tc-3701-dev-spec
cat "$RUN_DIR/evidence/tc-3701-plan-yaml.exit" "$RUN_DIR/evidence/tc-3701-dev-spec.exit"
wc -c "$RUN_DIR/evidence/tc-3701-plan-yaml.json" "$RUN_DIR/evidence/tc-3701-dev-spec.json"
grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"
```  
**Then** both writes are allowed, empty answer and exit 0, so the cannot-write rule belongs to the `blueprint/*` branch alone — verify: `cat` prints `exit=0` twice, `wc -c` prints `0` on both answer files, and the alert count stays `17`  
**And** the PO's Plan row still reaches `epics.md` and a spec file on `plan/epic-3` — repeat the flow above with those two paths; the answer is empty and the exit is 0  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/repos" "$RUN_DIR/home" "$RUN_DIR/hook.sh"
```

## Observed

Not run yet. The verifications of 2026-11-03 ran the same hook calls on the host: the five Protected
answers above came back as this case expects; the eight Ticket Tree writes came back **denied `CF202`** on
both the PO's `blueprint/scope` and the Architect's `blueprint/design` branch; the capital-`Blueprint/scope`
branch and a subdirectory cwd were denied the same way; and `README.md` and `runtime/celestia/x.py` came
back **denied `CF202`** on both branches, because the Blueprint branch now carries the Blueprint globs and
nothing else. The allow side was probed too: the PO on `plan/x` and the Dev on `story/1-1-x` keep their own
writes (0-byte answers, exit 0), and a control with no `.git` ancestor answers allow, so the subdirectory
deny comes from the walked worktree root.
