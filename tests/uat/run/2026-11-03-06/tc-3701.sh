#!/bin/bash
# TC-3.7-01, run verbatim from the case file. Each case block runs as written; the verify commands
# from the `verify:` lines follow each block and write to evidence/tc-3701-checks.txt.
set -u
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-03-06
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$PROJECT_ROOT" || exit 1
CHECKS="$RUN_DIR/evidence/tc-3701-checks.txt"
: > "$CHECKS"
check() {
  echo "### $*" | tee -a "$CHECKS"
  "$@" 2>&1 | tee -a "$CHECKS"
  echo "--- rc=$?" | tee -a "$CHECKS"
}

### Preconditions
check test -f "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py"
check ls "$RUN_DIR/evidence"
check uv --version

### Given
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

### Then: four branches
check cat "$RUN_DIR/evidence/tc-3701-branches.txt"

### When: the PO writes intent, prds and holdouts
P=.ai-aftifacts/planning-artifacts
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/intent/intent.md" tc-3701-po-intent
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/prds/prd-shop/prd.md" tc-3701-po-prds
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/holdouts/HS-7.md" tc-3701-po-holdouts
check cat "$RUN_DIR/evidence"/tc-3701-po-*.exit
check grep -c '^exit=0$' "$RUN_DIR/evidence"/tc-3701-po-*.exit
check wc -c "$RUN_DIR/evidence/tc-3701-po-intent.json" "$RUN_DIR/evidence/tc-3701-po-prds.json" "$RUN_DIR/evidence/tc-3701-po-holdouts.json"

### When: the PO writes architecture and design
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/architecture/arch-shop/ARCHITECTURE-SPINE.md" tc-3701-po-architecture
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/design/README.md" tc-3701-po-design
check cat "$RUN_DIR/evidence/tc-3701-po-architecture.json" "$RUN_DIR/evidence/tc-3701-po-design.json"
check grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-po-*.json
check grep -c 'CF202' "$RUN_DIR/evidence/tc-3701-po-architecture.json"

### When: the Architect writes its own globs, then the PO's
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/architecture/arch-shop/ARCHITECTURE-SPINE.md" tc-3701-ar-architecture
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/design/README.md" tc-3701-ar-design
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/intent/intent.md" tc-3701-ar-intent
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/prds/prd-shop/prd.md" tc-3701-ar-prds
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/holdouts/HS-7.md" tc-3701-ar-holdouts
check cat "$RUN_DIR/evidence"/tc-3701-ar-*.exit
check grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-ar-*.json
check grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"

### When: the Ticket Tree files on both Blueprint branches
I=.ai-aftifacts/implementation-artifacts
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$P/epics.md" tc-3701-po-epics
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$I/factory-plan.yaml" tc-3701-po-plan-yaml
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" "$I/sprint-status.yaml" tc-3701-po-sprint
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" ".ai-aftifacts/specs/spec-x/SPEC.md" tc-3701-po-spec
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$P/epics.md" tc-3701-ar-epics
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$I/factory-plan.yaml" tc-3701-ar-plan-yaml
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" "$I/sprint-status.yaml" tc-3701-ar-sprint
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" ".ai-aftifacts/specs/spec-x/SPEC.md" tc-3701-ar-spec
check grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-po-epics.json \
  "$RUN_DIR/evidence"/tc-3701-po-plan-yaml.json "$RUN_DIR/evidence"/tc-3701-po-sprint.json \
  "$RUN_DIR/evidence"/tc-3701-po-spec.json "$RUN_DIR/evidence"/tc-3701-ar-epics.json \
  "$RUN_DIR/evidence"/tc-3701-ar-plan-yaml.json "$RUN_DIR/evidence"/tc-3701-ar-sprint.json \
  "$RUN_DIR/evidence"/tc-3701-ar-spec.json
check grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"

### When: a plain file and a source file on both Blueprint branches
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" README.md tc-3701-po-readme
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/po" runtime/celestia/x.py tc-3701-po-runtime
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" README.md tc-3701-ar-readme
. "$RUN_DIR/hook.sh" architect architect "$RUN_DIR/repos/architect" runtime/celestia/x.py tc-3701-ar-runtime
check grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3701-po-readme.json \
  "$RUN_DIR/evidence"/tc-3701-po-runtime.json "$RUN_DIR/evidence"/tc-3701-ar-readme.json \
  "$RUN_DIR/evidence"/tc-3701-ar-runtime.json
check grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"

### When: the PO on plan/epic-3 and the Dev on story/1-1-x
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/plan" "$I/factory-plan.yaml" tc-3701-plan-yaml
. "$RUN_DIR/hook.sh" dev dev "$RUN_DIR/repos/story" "$I/spec-1-1-x.md" tc-3701-dev-spec
check cat "$RUN_DIR/evidence/tc-3701-plan-yaml.exit" "$RUN_DIR/evidence/tc-3701-dev-spec.exit"
check wc -c "$RUN_DIR/evidence/tc-3701-plan-yaml.json" "$RUN_DIR/evidence/tc-3701-dev-spec.json"
check grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"

### And: the PO's Plan row still reaches epics.md and a spec on plan/epic-3
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/plan" "$P/epics.md" tc-3701-plan-epics
. "$RUN_DIR/hook.sh" po po "$RUN_DIR/repos/plan" ".ai-aftifacts/specs/spec-x/SPEC.md" tc-3701-plan-spec
check cat "$RUN_DIR/evidence/tc-3701-plan-epics.exit" "$RUN_DIR/evidence/tc-3701-plan-spec.exit"
check wc -c "$RUN_DIR/evidence/tc-3701-plan-epics.json" "$RUN_DIR/evidence/tc-3701-plan-spec.json"
check grep -c '"rule":"protected-path"' "$FACTORY_HOME/spool/hooks.jsonl"

# The spool is the observation the case counts; keep it before Cleanup removes the home.
cp "$FACTORY_HOME/spool/hooks.jsonl" "$RUN_DIR/evidence/tc-3701-spool.jsonl"

### Cleanup
rm -rf "$RUN_DIR/repos" "$RUN_DIR/home" "$RUN_DIR/hook.sh"
