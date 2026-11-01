. "$RUN_DIR/env.sh"
set -o pipefail
EVID="$RUN_DIR/evidence"
mkdir -p "$EVID"
for step in \
  ".ai-aftifacts/planning-artifacts/epics.md" \
  "bmad-create-epics-and-stories" \
  ".claude/skills/bmad-create-epics-and-stories/templates/epics-template.md" \
  "## Epic <N>: <title>" \
  "### Story <N>.<M>: <title>" \
  ".claude/skills/bmad-sprint-planning/scripts/sprint_plan.py generate" \
  "--epic-file" "--status-file" "--stories-dir" "--project" "--date" \
  ".ai-aftifacts/implementation-artifacts/sprint-status.yaml" \
  ".claude/skills/bmad-build/compile-epic-context.md" \
  ".ai-aftifacts/implementation-artifacts/epic-<N>-context.md" \
  "flow: project" \
  "spec-<epic>-<story>-<slug>.md" \
  "A Lab never compiles epic context" \
  "in the order its \`### Story <N>.<M>\` heading has in \`epics.md\`"
do
  count=$(grep -Fc -- "$step" "$PROJECT_ROOT/skills/factory-po/SKILL.md")
  test "$count" -ge 1 && echo "$step=ok" || echo "$step=FAIL"
done > "$EVID/tc-3301-steps.txt"
cat "$EVID/tc-3301-steps.txt"
mkdir -p "$RUN_DIR/spec-tree/.ai-aftifacts/implementation-artifacts" \
  "$RUN_DIR/spec-tree/.ai-aftifacts/specs/spec-password-reset/stories"
awk '
  /^```/ { fence = !fence }
  !fence && /^### Project flow$/ { section = 1; next }
  !fence && section && /^### / { section = 0 }
  section && /^```yaml$/ { block = ""; fenced = 1; next }
  section && fenced && /^```$/ { if (block ~ /^version: 1/) printf "%s", block; fenced = 0; next }
  section && fenced { block = block $0 "\n" }
' "$PROJECT_ROOT/skills/factory-po/SKILL.md" \
  > "$RUN_DIR/spec-tree/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
printf '# Reset password by email link\n' \
  > "$RUN_DIR/spec-tree/.ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md"
cd "$PROJECT_ROOT"
PYTHONPATH=runtime uv run --no-project --with pyyaml==6.0.2 --with jsonschema==4.26.0 \
  python - "$RUN_DIR/spec-tree" 2>&1 <<'PY' | tee "$EVID/tc-3301-plan-read.txt"
import re
import sys
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository

skill = Path("skills/factory-po/SKILL.md").read_text(encoding="utf-8").splitlines()
start = skill.index("### Project flow")
end, fenced = len(skill), False
for index in range(start + 1, len(skill)):
    if skill[index].startswith("```"):
        fenced = not fenced
    elif not fenced and re.match(r"^#{2,3} ", skill[index]):
        end = index
        break
headings = re.findall(r"^### Story (\d+)\.(\d+):", "\n".join(skill[start:end]), re.MULTILINE)
bmad_order = [f"{epic}-{story}" for epic, story in headings]

target = YamlPlanRepository(Path(sys.argv[1]), PyYamlParser(), JsonschemaValidator())
units = target.work_units()
stories = target.stories()
for unit in units:
    print(f"unit={unit.id} flow={unit.flow} reason={unit.reason}")
for story in stories:
    spec = story.spec_file.name if story.spec_file else "none"
    print(f"story={story.id} unit={story.unit} kind={story.kind} spec={spec}")
flows = [unit.flow for unit in units]
planned = [story.id for story in stories if story.unit == "epic-4"]
print(f"bmad-order={bmad_order}")
print(f"flows={'ok' if flows == ['project', 'quick'] else 'FAIL'}")
print(f"epic-order={'ok' if planned == bmad_order == ['4-1', '4-2'] else 'FAIL'}")
print(f"quick-spec={'ok' if stories[-1].spec_file is not None else 'FAIL'}")
PY
reader_rc=$?
echo "exit=$reader_rc" | tee -a "$EVID/tc-3301-plan-read.txt"
if [ -s "$EVID/tc-3301-steps.txt" ] && ! grep -q "=FAIL" "$EVID/tc-3301-steps.txt"; then
  echo "steps=ok"
else
  echo "steps=FAIL"
fi
test "$reader_rc" -eq 0 && echo "plan-read=ok" || echo "plan-read=FAIL"
