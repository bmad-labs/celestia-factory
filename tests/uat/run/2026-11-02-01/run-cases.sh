#!/bin/sh
# TC-3.3-01 (both parts) and TC-3.3-02, copied from the case file. Run from any folder.
set -u
. "$(dirname "$0")/env.sh"
EVID="$RUN_DIR/evidence"
mkdir -p "$EVID"

{
  echo "host=$(hostname)"
  echo "guest_uname=$(uname -sr)"
  echo "PROJECT_ROOT=$PROJECT_ROOT"
  echo "RUN_DIR=$RUN_DIR"
  echo "project_section_count=$(grep -c '^### Project flow$' "$PROJECT_ROOT/skills/factory-po/SKILL.md")"
  echo "skill_sha256=$(shasum -a 256 "$PROJECT_ROOT/skills/factory-po/SKILL.md" | cut -d' ' -f1)"
  echo "uv=$(uv --version 2>&1)"
  echo "node=$(node --version 2>&1)"
  echo "git_head=$(git -C "$PROJECT_ROOT" rev-parse HEAD 2>/dev/null || echo no-git)"
} > "$EVID/tc-3301-preconditions.txt" 2>&1
cat "$EVID/tc-3301-preconditions.txt"

# ---- TC-3.3-01, first part ----
{
. "$RUN_DIR/env.sh"
set -o pipefail
EVID="$RUN_DIR/evidence"
mkdir -p "$EVID"
for step in \
  ".ai-aftifacts/planning-artifacts/epics.md" \
  "bmad-create-epics-and-stories" \
  ".claude/skills/bmad-create-epics-and-stories/templates/epics-template.md" \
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
cp "$RUN_DIR/spec-tree/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" \
  "$EVID/tc-3301-extracted-plan.yaml"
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
grep -q "=FAIL" "$EVID/tc-3301-steps.txt" && echo "steps=FAIL" || echo "steps=ok"
test "$reader_rc" -eq 0 && echo "plan-read=ok" || echo "plan-read=FAIL"
} 2>&1 | tee "$EVID/tc-3301-console.txt"

# ---- TC-3.3-01, second part ----
{
. "$RUN_DIR/env.sh"
cd "$PROJECT_ROOT"
uv run --no-project tools/render_agent_commands.py --check \
  > "$RUN_DIR/evidence/tc-3301-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3301-render.txt"
cat "$RUN_DIR/evidence/tc-3301-render.txt"
} 2>&1 | tee "$EVID/tc-3301-render-console.txt"

# ---- TC-3.3-02 (same case file, not in the plan index) ----
{
. "$RUN_DIR/env.sh"
set -o pipefail
EVID="$RUN_DIR/evidence"
mkdir -p "$EVID" "$RUN_DIR/epics"
awk '
  /^```/ { fence = !fence }
  !fence && /^### Project flow$/ { section = 1; next }
  !fence && section && /^### / { section = 0 }
  section && /^```markdown$/ { block = ""; fenced = 1; next }
  section && fenced && /^```$/ { if (block != "") printf "%s", block; fenced = 0; next }
  section && fenced { block = block $0 "\n" }
' "$PROJECT_ROOT/skills/factory-po/SKILL.md" > "$RUN_DIR/epics/epics.md"
cat "$RUN_DIR/epics/epics.md"
uv run --no-project "$PROJECT_ROOT/.claude/skills/bmad-sprint-planning/scripts/sprint_plan.py" generate \
  --epic-file "$RUN_DIR/epics/epics.md" \
  --status-file "$RUN_DIR/epics/sprint-status.yaml" \
  --stories-dir "$RUN_DIR/epics" \
  --project "uat" --date "$(date '+%m-%d-%Y %H:%M')" \
  > "$EVID/tc-3302-sprint-report.json" 2>&1
sprint_rc=$?
cat "$EVID/tc-3302-sprint-report.json"
for key in "4-1-send-an-email-when-a-build-fails:" "4-2-send-a-daily-digest:"
do
  grep -q "^  $key" "$RUN_DIR/epics/sprint-status.yaml" \
    && echo "$key=ok" || echo "$key=FAIL"
done | tee "$EVID/tc-3302-keys.txt"
grep -Fc '# Epic {N} Context: {Epic Title}' \
  "$PROJECT_ROOT/.claude/skills/bmad-build/compile-epic-context.md" \
  > "$EVID/tc-3302-context-format.txt"
grep -Fc 'Its first line is' "$PROJECT_ROOT/skills/factory-po/SKILL.md" \
  > "$EVID/tc-3302-context-rule.txt"
cat "$EVID/tc-3302-context-format.txt" "$EVID/tc-3302-context-rule.txt"
test "$sprint_rc" -eq 0 && echo "sprint=ok" || echo "sprint=FAIL"
grep -q '"warnings": \[\]' "$EVID/tc-3302-sprint-report.json" \
  && echo "warnings=ok" || echo "warnings=FAIL"
cp "$RUN_DIR/epics/sprint-status.yaml" "$EVID/tc-3302-sprint-status.yaml"
cp "$RUN_DIR/epics/epics.md" "$EVID/tc-3302-epics.md"
} 2>&1 | tee "$EVID/tc-3302-console.txt"

# ---- Cleanup from the case file ----
rm -rf "$RUN_DIR/spec-tree" "$RUN_DIR/epics"
test -e "$RUN_DIR/spec-tree" && echo "spec-tree=exists" || echo "spec-tree=removed"
test -e "$RUN_DIR/epics" && echo "epics=exists" || echo "epics=removed"
