# TC-3.2-01: The PO skill plans a small requirement in the quick flow

Proves Story 3.2: the `factory-po` skill carries the quick-flow procedure, so the PO writes the
`bmad-spec` folder, the `stories.yaml` entries and the `factory-plan.yaml` entries without the User
directing it. The plan example in the skill must read on the first try through the Story 3.1 reader.

**Status**: PASS (2026-11-02, `tests/uat/run/2026-11-01-21`)

**Host / environment**: the checkout's `skills/factory-po/SKILL.md` and `runtime/celestia`; no runner,
no GitHub and no keychain.

## Preconditions

- [ ] `$PROJECT_ROOT/skills/factory-po/SKILL.md` holds the section (verify: `grep -c '^## Plan$' "$PROJECT_ROOT/skills/factory-po/SKILL.md"` prints `1`)
- [ ] `$RUN_DIR` names this run's folder, and `$RUN_DIR/env.sh` exists (verify: `test -f "$RUN_DIR/env.sh" && echo ok` prints `ok`); the case makes `$RUN_DIR/evidence` itself

---

### TC-3.2-01: the section names the quick-flow files, the field rules and the Plan PR

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6 table, AD-9 `:301`, AD-19, AD-23 Plan row; FR-4, FR-29; `epics.md` Story 3.2

**Given** the `factory-po` skill, which the PO loads at every boot  
**When** its `## Plan` section is read for the file names and the rules, and the plan example in it is
read by the Story 3.1 reader  
````bash
. "$RUN_DIR/env.sh"
set -o pipefail
EVID="$RUN_DIR/evidence"
mkdir -p "$EVID"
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
awk '
  /^## Plan$/ { plan = 1 }
  plan && /^## [^#]/ && !/^## Plan$/ { plan = 0 }
  plan && /^```yaml$/ { block = ""; fenced = 1; next }
  plan && fenced && /^```$/ { if (block ~ /^version: 1/) printf "%s", block; fenced = 0; next }
  plan && fenced { block = block $0 "\n" }
' "$PROJECT_ROOT/skills/factory-po/SKILL.md" \
  > "$RUN_DIR/spec-tree/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"
: > "$RUN_DIR/spec-tree/.ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md"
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
````  
**Then** the section names `bmad-spec`, `factory-plan.yaml`, `stories.yaml` and `kind: plan`  
**And** it forbids a `status` field in `stories.yaml`, requires a `blueprint_refs` entry on every Story, and orders overlapping `touches` globs one after another  
**And** the three `grep` counts each print `ok`  
**And** the example plan prints one `flow=quick` unit and one Story, the reader exits `0`, and it finds the Story's `stories/<id>-<slug>.md` spec, so the plan passes on the first read  

### TC-3.2-01 (second part): the generated command block stays the renderer's

**Priority**: High

**Given** the skill with the new section outside the generated block  
**When** the renderer checks it  
```bash
. "$RUN_DIR/env.sh"
cd "$PROJECT_ROOT"
uv run --no-project tools/render_agent_commands.py --check \
  > "$RUN_DIR/evidence/tc-3201-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3201-render.txt"
cat "$RUN_DIR/evidence/tc-3201-render.txt"
```  
**Then** the renderer exits `0` and prints nothing  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/spec-tree"
```

## Observed (2026-11-02)

See `tests/uat/run/2026-11-01-21/summary.md`.
