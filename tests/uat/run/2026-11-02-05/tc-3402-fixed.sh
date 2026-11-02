#!/bin/bash
# TC-3.4-02, the two steps that fail as written: the reader needs the jsonschema and pyyaml deps, and
# the depends_on line sits one line below what `grep -A3` prints. Same commands, deps and context fixed.
set +e
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
export PROJECT_ROOT="$HOME/celestia-factory"
export RUN_DIR="$HOME/uat/run/2026-11-02-05"
cd "$PROJECT_ROOT" || exit 1

mkdir -p "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts"
awk '/^### Setup Stories first/{on=1} on && /^```yaml/{y=1; next} y && /^```/{exit} y' \
  skills/factory-po/SKILL.md > "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"

uv run --no-project --with jsonschema==4.26.0 --with pyyaml==6.0.2 python -c "
import sys
from pathlib import Path
sys.path.insert(0, '$PROJECT_ROOT/runtime')
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.files.repositories.yaml_plan_repository import PLAN_PATH, YamlPlanRepository
plan = YamlPlanRepository(Path('$RUN_DIR/setup-plan'), PyYamlParser(), JsonschemaValidator())
print([(story.id, story.kind) for story in plan.stories()])
" > "$RUN_DIR/evidence/tc-3402-plan-fixed.txt" 2>&1
cat "$RUN_DIR/evidence/tc-3402-plan-fixed.txt"

echo "=== depends_on, five lines of context"
grep -A5 'id: checkout.1' "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" \
  | tee "$RUN_DIR/evidence/tc-3402-depends.txt"

rm -rf "$RUN_DIR/setup-plan"
test ! -e "$RUN_DIR/setup-plan" && echo cleaned
