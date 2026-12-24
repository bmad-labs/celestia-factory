# TC-2.12-03: Every Role skill states the writing rules, and the generated block is untouched

Proves Story 2.12 acceptance criterion 2 (last part) and its constraint: the Role skills' shared writing
rules put the point first (what happened, what is needed, the recommendation), forbid a file and line
alone, and require the code inline; a status update is not an Escalation. The renderer's generated
command block stays clean.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-16`)

**Host / environment**: the checkout's `skills/` folder and `tools/render_agent_commands.py`; no runner
needed.

## Preconditions

- [ ] `$PROJECT_ROOT/skills` holds the seven Role skills (verify: `ls "$PROJECT_ROOT/skills" | grep -c '^factory-'` prints `8`, the User's `factory` included)

---

### TC-2.12-03: the seven Role skills carry the same writing rules

**Priority**: High
**Design Ref**: `03-ingress-api/rpc/agent.escalation.open.md`; FR-20; FR-17 "Status updates never notify the User"

**Given** the seven Role skills in `$PROJECT_ROOT/skills/factory-*/SKILL.md`  
**When** each one is read for the shared section  
```bash
. "$RUN_DIR/env.sh"
grep -l "## Write to the User" "$PROJECT_ROOT"/skills/factory-*/SKILL.md \
  > "$RUN_DIR/evidence/tc-21203-skills.txt"
wc -l < "$RUN_DIR/evidence/tc-21203-skills.txt"
grep -c "Quote the code inline in a short code block. Never give a file and a line alone." \
  "$PROJECT_ROOT"/skills/factory-*/SKILL.md | grep -c ':1$'
grep -c "Start from zero. First say what the Factory was doing and why, then the problem, then what you need." \
  "$PROJECT_ROOT"/skills/factory-*/SKILL.md | grep -c ':1$'
grep -c "A status update is not a message to the User." \
  "$PROJECT_ROOT"/skills/factory-*/SKILL.md | grep -c ':1$'
```  
**Then** seven files hold the section  
**And** each of the three rules appears exactly once in each of the seven  

### TC-2.12-03 (second part): the three Escalation Roles carry the ask rules, and the budget day

**Priority**: High

**Given** the Delivery Manager, the Review Lead and the Operations Director skills  
**When** they are read for the Escalation section  
```bash
. "$RUN_DIR/env.sh"
grep -l "## Ask the User" "$PROJECT_ROOT"/skills/factory-*/SKILL.md \
  > "$RUN_DIR/evidence/tc-21203-ask-skills.txt"
cat "$RUN_DIR/evidence/tc-21203-ask-skills.txt"
grep -c "factory:escalation" "$PROJECT_ROOT"/skills/factory-*/SKILL.md | grep -c ':1$'
grep -c "raise the budget, or wait (default, safe)" "$PROJECT_ROOT"/skills/factory-*/SKILL.md | grep -c ':1$'
grep -c "Never close an Escalation nobody answered." "$PROJECT_ROOT"/skills/factory-*/SKILL.md | grep -c ':1$'
```  
**Then** exactly the three skills hold the section  
**And** each one names the label, the budget day and the close rule once  

### TC-2.12-03 (third part): the generated command block still matches the API

**Priority**: Critical

**Given** the Role skills with the new sections outside the generated block  
**When** the renderer checks them  
```bash
. "$RUN_DIR/env.sh"
uv run --no-project "$PROJECT_ROOT/tools/render_agent_commands.py" --check \
  > "$RUN_DIR/evidence/tc-21203-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-21203-render.txt"
cat "$RUN_DIR/evidence/tc-21203-render.txt"
grep -c '`escalation open`' "$PROJECT_ROOT"/skills/factory-*/SKILL.md | grep -c ':1$'
```  
**Then** the renderer exits `0` and prints nothing  
**And** each skill that may open one lists `escalation open` exactly once, inside the generated block  

**Cleanup**:
```bash
true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-16/summary.md`.
