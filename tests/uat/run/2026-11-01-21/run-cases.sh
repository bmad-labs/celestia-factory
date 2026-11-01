#!/bin/bash
# Runs TC-3.2-01 and TC-3.2-01 (second part); the commands are the case file's two bash blocks.
set -u
cd "$(dirname "$0")"
export RUN_DIR="$(pwd)"
. "$RUN_DIR/env.sh"
EVID="$RUN_DIR/evidence"
mkdir -p "$EVID"

echo "== preconditions ==" | tee "$EVID/tc-3201-preconditions.txt"
echo -n "plan-heading-count=" | tee -a "$EVID/tc-3201-preconditions.txt"
grep -c '^## Plan$' "$PROJECT_ROOT/skills/factory-po/SKILL.md" | tee -a "$EVID/tc-3201-preconditions.txt"
echo "evidence-dir=ok" | tee -a "$EVID/tc-3201-preconditions.txt"
echo "host=$(hostname) project_root=$PROJECT_ROOT run_dir=$RUN_DIR" | tee -a "$EVID/tc-3201-preconditions.txt"
echo "git_head=$(git -C "$PROJECT_ROOT" rev-parse HEAD 2>/dev/null || echo 'no .git in this copy')" \
  | tee -a "$EVID/tc-3201-preconditions.txt"
echo "skill_sha256=$(shasum -a 256 "$PROJECT_ROOT/skills/factory-po/SKILL.md" | cut -d' ' -f1)" \
  | tee -a "$EVID/tc-3201-preconditions.txt"

set -o pipefail
grep -n "bmad-spec\|factory-plan.yaml\|stories.yaml\|kind: plan" \
  "$PROJECT_ROOT/skills/factory-po/SKILL.md" > "$EVID/tc-3201-names.txt"
cat "$EVID/tc-3201-names.txt"
grep -c "Never write a \`status\` field" "$PROJECT_ROOT/skills/factory-po/SKILL.md" \
  > "$EVID/tc-3201-no-status.txt"
grep -c "A Story with no Blueprint section to cite does not enter the plan." \
  "$PROJECT_ROOT/skills/factory-po/SKILL.md" > "$EVID/tc-3201-refs.txt"
grep -c "Two Stories with overlapping globs never run at once" \
  "$PROJECT_ROOT/skills/factory-po/SKILL.md" > "$EVID/tc-3201-touches.txt"
cat "$EVID/tc-3201-no-status.txt" "$EVID/tc-3201-refs.txt" \
  "$EVID/tc-3201-touches.txt"

mkdir -p "$RUN_DIR/spec-tree/.ai-aftifacts/implementation-artifacts" \
  "$RUN_DIR/spec-tree/.ai-aftifacts/specs/spec-password-reset/stories"
# The plan example is the `## Plan` yaml block that opens with `version: 1`.
awk '
  /^## Plan$/ { plan = 1 }
  plan && /^## [^#]/ && !/^## Plan$/ { plan = 0 }
  plan && /^```yaml$/ { block = ""; fenced = 1; next }
  plan && fenced && /^```$/ { if (block ~ /^version: 1/) printf "%s", block; fenced = 0; next }
  plan && fenced { block = block $0 "\n" }
' "$PROJECT_ROOT/skills/factory-po/SKILL.md" \
  > "$RUN_DIR/spec-tree/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
: > "$RUN_DIR/spec-tree/.ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md"
cp "$RUN_DIR/spec-tree/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" \
  "$EVID/tc-3201-extracted-plan.yaml"
cd "$PROJECT_ROOT"
PYTHONPATH=runtime uv run --no-project --with pyyaml==6.0.2 --with jsonschema==4.26.0 \
  python - "$RUN_DIR/spec-tree" 2>&1 <<'PY' | tee "$EVID/tc-3201-plan-read.txt"
import sys
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository

target = YamlPlanRepository(Path(sys.argv[1]), PyYamlParser(), JsonschemaValidator())
for unit in target.work_units():
    print(f"unit={unit.id} flow={unit.flow} reason={unit.reason}")
for story in target.stories():
    print(f"story={story.id} unit={story.unit} kind={story.kind} spec={story.spec_file.name}")
PY
reader_rc=$?
echo "exit=$reader_rc" | tee -a "$EVID/tc-3201-plan-read.txt"
for name in no-status refs touches; do
  test "$(cat "$EVID/tc-3201-$name.txt")" = 1 \
    && echo "$name=ok" || echo "$name=FAIL"
done
test "$reader_rc" -eq 0 && echo "plan-read=ok" || echo "plan-read=FAIL"
printf 'reader_rc=%s\n' "$reader_rc" > "$EVID/tc-3201-asserts.txt"

# Second part: the renderer.
cd "$PROJECT_ROOT"
uv run --no-project tools/render_agent_commands.py --check \
  > "$EVID/tc-3201-render.txt" 2>&1
render_rc=$?
echo "exit=$render_rc" >> "$EVID/tc-3201-render.txt"
cat "$EVID/tc-3201-render.txt"
printf 'render_rc=%s\n' "$render_rc" >> "$EVID/tc-3201-asserts.txt"
test "$render_rc" -eq 0 && echo "render=ok" || echo "render=FAIL"

# Cleanup, per the case.
rm -rf "$RUN_DIR/spec-tree"
echo "cleanup: spec-tree removed, exists=$([ -d "$RUN_DIR/spec-tree" ] && echo yes || echo no)"
