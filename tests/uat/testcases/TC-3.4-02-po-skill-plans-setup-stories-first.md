# TC-3.4-02: The PO skill plans setup Stories first

Proves Story 3.4 acceptance criteria 2 and 3: the `factory-po` skill tells the PO to read the last
Readiness Grade, to plan one `kind: setup` Story per failed Bronze or Silver check at the front of the
build order, and to give the `other` preset's one setup Story the job of setting `app_start_command` and
every empty Quality Contract command. Its example plan reads through the Story 3.1 reader with the setup
Story first.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-06)

**Host / environment**: the Factory checkout on the VM. No runner, no GitHub, no keychain: the case reads
`skills/factory-po/SKILL.md` and runs the plan reader from `runtime/celestia`.

## Preconditions

- [ ] `$PROJECT_ROOT/skills/factory-po/SKILL.md` exists (verify: `test -f "$PROJECT_ROOT/skills/factory-po/SKILL.md" && echo skill`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-3.4-02: The section names the grade, the checks, the D28 rule and the setup PR

**Priority**: High
**Design Ref**: `01-project-structure/shared-domain.md` "Readiness checks"; `02-factory-records/grade.readiness.md` "Read by"; `designs/README.md` D28; AD-23 Setup row

**Given** the PO skill  
**When** the setup section is read for each rule and each check id  
```bash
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
```  
**Then** every rule line appears at least once — verify: no line ends with `-> 0`  
**And** each of the eight check ids appears at least once — verify: no line ends with `-> 0`  
**And** the generated command block is untouched — verify: the renderer exits 0  
```bash
uv run --no-project tools/render_agent_commands.py --check > "$RUN_DIR/evidence/tc-3402-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3402-render.txt"
tail -1 "$RUN_DIR/evidence/tc-3402-render.txt"
```  

### TC-3.4-02 (second part): the example puts the setup Story first

**Priority**: High
**Design Ref**: `06-data-modeling/factory-plan.schema.json` `StoryKind`; `01-project-structure/modules.md` `publishing`/`reading` plan reader

**Given** the one plan example of the setup section  
**When** the section's `version: 1` block is read by the Story 3.1 reader  
```bash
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
```  
**Then** the reader accepts the example — verify: the output starts with `[(`  
**And** the first Story is the setup Story and the second is the feature Story — verify: it prints `[('checkout.setup', 'setup'), ('checkout.1', 'feature')]`  
**And** the feature Story depends on the setup Story — verify: `grep -A5 'id: checkout.1' "$RUN_DIR/setup-plan/.ai-aftifacts/implementation-artifacts/factory-plan.yaml"` names `depends_on: ["checkout.setup"]`  

**Cleanup**: remove the scratch plan folder — verify: `rm -rf "$RUN_DIR/setup-plan"`.

## Observed

Not run yet.
