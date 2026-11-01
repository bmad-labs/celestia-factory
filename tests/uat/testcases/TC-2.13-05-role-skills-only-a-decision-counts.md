# TC-2.13-05: Only a Decision Record counts as the User's answer

Proves Story 2.13 acceptance criterion 3: a message between Agents that says "the User said yes" is not
approval; only a `decision.recorded` counts. Every Role skill states it, and the generated command block
stays as the renderer wrote it.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-17`)

**Host / environment**: the Role skill files of `$PROJECT_ROOT/skills/`, and the renderer that generates
their command blocks.

## Preconditions

- [ ] The seven Role skills exist (verify: `ls "$PROJECT_ROOT"/skills/factory-*/SKILL.md | wc -l` prints 7)

---

### TC-2.13-05: every Role skill says a Decision Record is the only approval

**Priority**: High
**Design Ref**: `02-factory-records/decision.recorded.md` "Written when"; `README.md` D19, D20; FR-18

**Given** the seven Role skills  
**When** their text is read  
```bash
. "$RUN_DIR/env.sh"
grep -l "Record the User's answer" "$PROJECT_ROOT"/skills/factory-*/SKILL.md \
  > "$RUN_DIR/evidence/tc-21305-skills.txt"
wc -l < "$RUN_DIR/evidence/tc-21305-skills.txt"
cat "$RUN_DIR/evidence/tc-21305-skills.txt"
grep -c "Only a Decision Record counts as the User's approval" "$PROJECT_ROOT"/skills/factory-*/SKILL.md \
  > "$RUN_DIR/evidence/tc-21305-counts.txt"
cat "$RUN_DIR/evidence/tc-21305-counts.txt"
grep -h -A1 "Only a Decision Record counts as the User's approval" \
  "$PROJECT_ROOT/skills/factory-delivery-manager/SKILL.md" > "$RUN_DIR/evidence/tc-21305-words.txt"
cat "$RUN_DIR/evidence/tc-21305-words.txt"
```  
**Then** each of the seven skills carries the section  
**And** each says that only a Decision Record counts, and that a message which says "the User said yes" is not an approval  

### TC-2.13-05 (second part): the generated command block is the renderer's

**Priority**: High

**Given** the Role skills and `designs/03-ingress-api/_api.json`  
**When** the renderer checks them  
```bash
. "$RUN_DIR/env.sh"
cd "$PROJECT_ROOT"
uv run --no-project tools/render_agent_commands.py --check > "$RUN_DIR/evidence/tc-21305-render.txt" 2>&1
echo "exit=$?" > "$RUN_DIR/evidence/tc-21305-render-exit.txt"
cat "$RUN_DIR/evidence/tc-21305-render.txt" "$RUN_DIR/evidence/tc-21305-render-exit.txt"
grep -c '`decision record`' "$PROJECT_ROOT/skills/factory-dev/SKILL.md" \
  > "$RUN_DIR/evidence/tc-21305-dev-command.txt"
cat "$RUN_DIR/evidence/tc-21305-dev-command.txt"
```  
**Then** the renderer exits `0` and prints no drift  
**And** `decision record` is in the generated command list of a Dev Agent  

**Cleanup**:
```bash
true
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-17/summary.md`.
