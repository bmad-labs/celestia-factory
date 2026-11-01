# TC-2.10-08: Every Role skill says when to ask, and forbids skipping a step

Proves Story 2.10 acceptance criterion 5: all seven Role skills list the seven triggers for a Help Request,
forbid skipping a ladder step, and forbid retrying with a stronger model instead of asking; the generated
command block is untouched, so the renderer reports no drift.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-14`)

**Host / environment**: the checkout's `skills/factory-*/SKILL.md`; the renderer runs from the repo root.

## Preconditions

- [ ] The seven Role skills exist (verify: `ls -d "$PROJECT_ROOT"/skills/factory-*` prints `factory`, `factory-po`, `factory-architect`, `factory-delivery-manager`, `factory-review-lead`, `factory-operations-director`, `factory-dev`, `factory-validator`)

---

### TC-2.10-08: the seven skills carry the ask rules, and the generated block is clean

**Priority**: High
**Design Ref**: PRD FR-34; `README.md` D19; `01-project-structure/modules.md` `help`

**Given** the seven Role skills and the command renderer  
**When** the ask section of each skill and the renderer's drift check are read  
```bash
for skill in "$PROJECT_ROOT"/skills/factory-*/SKILL.md; do
  name=$(basename "$(dirname "$skill")")
  printf '%s ask=%s trigger=%s skip=%s model=%s reply=%s\n' "$name" \
    "$(grep -c '^## Ask for help' "$skill")" \
    "$(grep -c 'the budget is used up' "$skill")" \
    "$(grep -c 'Never skip a step' "$skill")" \
    "$(grep -c 'Never retry with a stronger model' "$skill")" \
    "$(grep -c 'help-request reply' "$skill")"
done > "$RUN_DIR/evidence/tc-2108-skills.txt"
uv run --no-project "$PROJECT_ROOT/tools/render_agent_commands.py" --check \
  > "$RUN_DIR/evidence/tc-2108-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-2108-render.txt"
```
**Then** all seven skills hold the ask section — verify: `grep -c 'ask=1 trigger=1 skip=1 model=1 reply=' "$RUN_DIR/evidence/tc-2108-skills.txt"` prints `7`, and every line's `reply=` count is at least `1` (the generated command block names the command too)  
**And** the seven triggers are named — verify: `sed -n '/## Ask for help/,/## Commands/p' "$PROJECT_ROOT/skills/factory-dev/SKILL.md"` prints `blocked`, `3 tries failed`, `the goal is unclear`, `two documents disagree`, `a tool, an access right or a secret is missing`, `the budget is used up` and `a discussion is stuck`  
**And** the two prohibitions are there — verify: `grep -c 'Never skip a step\|Never retry with a stronger model' "$PROJECT_ROOT/skills/factory-dev/SKILL.md"` prints `2`  
**And** the generated command block is untouched — verify: `tail -1 "$RUN_DIR/evidence/tc-2108-render.txt"` prints `exit=0` and the file holds no drift line  

**Cleanup**:
```bash
true
```

## Observed

1. All seven skills reported `ask=1 trigger=1 skip=1 model=1` and a `reply=` count of 2 (the ask section
   names `help-request reply` once and the generated command block lists it once).
2. `factory-dev`'s ask section lists all seven triggers and both prohibitions in short lines, between `## Boot`
   and `## Commands`.
3. `tools/render_agent_commands.py --check` exited 0 and printed nothing: the generated command block is
   untouched.
