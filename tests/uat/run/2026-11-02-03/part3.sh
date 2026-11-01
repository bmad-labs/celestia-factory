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
  > "$EVID/tc-3301-sprint-report.json" 2>&1
sprint_rc=$?
cat "$EVID/tc-3301-sprint-report.json"
for key in "4-1-send-an-email-when-a-build-fails:" "4-2-send-a-daily-digest:"
do
  grep -q "^  $key" "$RUN_DIR/epics/sprint-status.yaml" \
    && echo "$key=ok" || echo "$key=FAIL"
done | tee "$EVID/tc-3301-keys.txt"
grep -Fc '# Epic {N} Context: {Epic Title}' \
  "$PROJECT_ROOT/.claude/skills/bmad-build/compile-epic-context.md" \
  > "$EVID/tc-3301-context-format.txt"
grep -Fc 'Its first line is' "$PROJECT_ROOT/skills/factory-po/SKILL.md" \
  > "$EVID/tc-3301-context-rule.txt"
cat "$EVID/tc-3301-context-format.txt" "$EVID/tc-3301-context-rule.txt"
test "$sprint_rc" -eq 0 && echo "sprint=ok" || echo "sprint=FAIL"
grep -q '"warnings": \[\]' "$EVID/tc-3301-sprint-report.json" \
  && echo "warnings=ok" || echo "warnings=FAIL"
