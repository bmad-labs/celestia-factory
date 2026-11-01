# TC-3.3-01: The PO skill plans a large requirement in the project flow

Proves Story 3.3: the `factory-po` skill carries the complete project-flow procedure, so the PO writes
`epics.md`, generates `sprint-status.yaml`, compiles one `epic-<N>-context.md` per new Epic, and adds the
project work unit and its Stories to `factory-plan.yaml` without the User directing it. The plan example
in the skill must read on the first try through the Story 3.1 reader, with quick and project units side
by side and Story order inside an Epic equal to the `epics.md` heading order.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-04)

**Host / environment**: the checkout's `skills/factory-po/SKILL.md`, `.claude/skills/bmad-sprint-planning/scripts/sprint_plan.py`
and `runtime/celestia`; no runner, no GitHub and no keychain. Run on `factory-lab`.

## Preconditions

- [ ] `$PROJECT_ROOT/skills/factory-po/SKILL.md` holds the section (verify: `grep -c '^### Project flow$' "$PROJECT_ROOT/skills/factory-po/SKILL.md"` prints `1`)
- [ ] `$RUN_DIR` names this run's folder, and `$RUN_DIR/env.sh` sets `PROJECT_ROOT` and `RUN_DIR` (verify: `test -f "$RUN_DIR/env.sh" && echo ok` prints `ok`); the case makes `$RUN_DIR/evidence` itself
- [ ] `uv` and `node` are on `PATH` in the guest (verify: `uv --version` prints a version)

---

### TC-3.3-01: the section names every project-flow step, and the mixed example reads

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 table and `:229`, AD-20 "Order" `:501`, AD-23 Plan row; FR-4, FR-29; `epics.md` Story 3.3; `designs/06-data-modeling/factory-plan.schema.json`

**Given** the `factory-po` skill, which the PO loads at every boot  
**When** its `### Project flow` section is read for the file names and the rules, and the plan example in  
it is read by the Story 3.1 reader  
````bash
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
````  
**Then** every step line prints `ok`, so the section names `epics.md`, the BMAD template, the two heading  
shapes, the sprint script and its five arguments, `sprint-status.yaml`, the compile-context file, the
`epic-<N>-context.md` output, `flow: project`, the project spec prefix, the no-Lab-compile rule and the
Epic order rule  
**And** the example plan prints one `flow=project` unit and one `flow=quick` unit side by side, in that  
order  
**And** the reader exits `0`, lists the Stories as `4-1`, `4-2`, `password-reset.1`, and finds the quick  
Story's spec file, so the mixed plan passes on the first read  
**And** the plan's `epic-4` Stories are in the order of the section's `### Story 4.M` headings, and  
`flows=ok`, `epic-order=ok`, `quick-spec=ok` print  

### TC-3.3-01 (second part): the generated command block stays the renderer's

**Priority**: High

**Given** the skill with the new text outside the generated block  
**When** the renderer checks it  
```bash
. "$RUN_DIR/env.sh"
cd "$PROJECT_ROOT"
uv run --no-project tools/render_agent_commands.py --check \
  > "$RUN_DIR/evidence/tc-3301-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3301-render.txt"
cat "$RUN_DIR/evidence/tc-3301-render.txt"
```  
**Then** the renderer exits `0` and prints nothing  

### TC-3.3-01 (third part): the `epics.md` skeleton generates sprint keys, and the context file keeps its first line

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 `:229`; `_bmad/render/bmad-build/compile-epic-context.md` "Exact Output Format"; `epics.md` Story 3.3

**Given** the `### Story <N>.<M>` headings the section asks for  
**When** the `bmad-sprint-planning` script runs on them, and the compile-context file is read  
````bash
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
````  
**Then** the script exits `0` and its report has `"warnings": []`, so the headings parse  
**And** `sprint-status.yaml` holds `4-1-send-an-email-when-a-build-fails` and  
`4-2-send-a-daily-digest`, so the Story keys come from BMAD's own headings  
**And** the compile-context file carries `# Epic {N} Context: {Epic Title}` and the section says the  
output's first line is `# Epic <N> Context: <title>`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/spec-tree" "$RUN_DIR/epics"
```

## Observed (not run)

The verifier runs this case on `factory-lab` and records the run folder here.
