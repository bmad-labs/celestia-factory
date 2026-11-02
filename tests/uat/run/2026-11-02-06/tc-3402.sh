#!/bin/bash
# TC-3.4-02, the case's blocks as written. Only the harness variables the case assumes are set here.
export RUN_DIR="$HOME/celestia-factory/tests/uat/run/2026-11-02-06"
export PROJECT_ROOT="$HOME/celestia-factory"
# A non-interactive SSH shell starts with /usr/bin:/bin:/usr/sbin:/sbin, so Homebrew's `uv` is absent.
# This is the harness PATH (AGENTS.md section 15's toolchain), not part of the case text.
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
set -o pipefail

echo "=== When: the section is read for each rule and each check id"
cd "$PROJECT_ROOT"
{
  for line in \
    'celestia records tail --record readiness --n 1' \
    'failed_checks' \
    'Bronze and Silver tiers' \
    'before any feature Story' \
    '`other` preset' \
    '`app_start_command`' \
    '`checks.<name>.command`' \
    'kind: setup' \
    'story_id' \
    '`main` → `staging` sync'
  do
    printf '%s -> %s\n' "$line" "$(grep -Fc "$line" skills/factory-po/SKILL.md)"
  done
  for check in readme gitignore blueprint ci-workflow pr-template app-start ci-green holdouts-on-staging
  do
    printf '%s -> %s\n' "$check" "$(grep -Fc "\`$check\`" skills/factory-po/SKILL.md)"
  done
} > "$RUN_DIR/evidence/tc-3402-section.txt"
cat "$RUN_DIR/evidence/tc-3402-section.txt"

echo "=== Then: the generated command block is untouched"
uv run --no-project tools/render_agent_commands.py --check > "$RUN_DIR/evidence/tc-3402-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3402-render.txt"
tail -1 "$RUN_DIR/evidence/tc-3402-render.txt"

echo "=== When: the section's version 1 block is read by the Story 3.1 reader"
cd "$PROJECT_ROOT"
mkdir -p "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts"
awk '/^### Setup Stories first/{on=1} on && /^```yaml/{y=1; next} y && /^```/{exit} y' \
  skills/factory-po/SKILL.md > "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
head -3 "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
uv run --no-project --with jsonschema==4.26.0 --with pyyaml==6.0.2 python -c "
import sys
from pathlib import Path
sys.path.insert(0, '$PROJECT_ROOT/runtime')
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.files.repositories.yaml_plan_repository import PLAN_PATH, YamlPlanRepository
plan = YamlPlanRepository(Path('$RUN_DIR/setup-plan'), PyYamlParser(), JsonschemaValidator())
print([(story.id, story.kind) for story in plan.stories()])
" > "$RUN_DIR/evidence/tc-3402-plan.txt" 2>&1
cat "$RUN_DIR/evidence/tc-3402-plan.txt"

echo "=== Then: the feature Story depends on the setup Story"
grep -A5 'id: checkout.1' "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"

echo "=== Cleanup"
rm -rf "$RUN_DIR/setup-plan"
