# TC-2.7-04: Every Role skill names its own save list and ends with `celestia final-save`

Proves Story 2.7's Role-skill requirement: the five shared Agents get Diary, Agent Memory and a Wiki
Proposal (the Delivery Manager also every Lab Wiki), the two Lab Agents get Diary and their Lab Wiki, and
the generated command block still matches `_api.json`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-20`).

**Host / environment**: the checkout under `$PROJECT_ROOT`; no runner and no scratch home are needed.

## Preconditions

- [ ] The checkout holds the seven Role skills (verify: `ls "$PROJECT_ROOT"/skills/factory-*/SKILL.md`)

---

### TC-2.7-04: Seven skills, one save list each

**Priority**: High
**Design Ref**: `03-ingress-api/agent-commands.md` D19; `01-project-structure/README.md` "Role skills"; `epics.md` Story 2.7

**Given** the Role skills in `skills/`  
**When** each `## Final save` section is read and the renderer's `--check` runs  
```bash
sh -c '
  cd "$PROJECT_ROOT"
  for skill in factory-po factory-architect factory-review-lead factory-operations-director factory-dev factory-validator factory-delivery-manager; do
    echo "== $skill"
    sed -n "/^## Final save$/,/^## Commit trailers$/p" "skills/$skill/SKILL.md"
  done > "$RUN_DIR/evidence/tc-2704-skills.txt" 2>&1
  uv run --no-project tools/render_agent_commands.py --check > "$RUN_DIR/evidence/tc-2704-render.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2704-render.txt"
'
```
**Then** all seven skills end their save list with `celestia final-save` — verify: `grep -c "celestia final-save" "$RUN_DIR/evidence/tc-2704-skills.txt"` prints `7`  
**And** the five shared Agents name a Wiki Proposal — verify: `grep -c "celestia wiki propose" "$RUN_DIR/evidence/tc-2704-skills.txt"` prints `5`  
**And** the Delivery Manager names every Lab Wiki — verify: the `factory-delivery-manager` block holds `Every Lab Wiki`  
**And** the two Lab Agents name their Lab Wiki — verify: the `factory-dev` and `factory-validator` blocks hold `Your Lab Wiki` and `celestia wiki write`  
**And** the generated command block still matches `_api.json` — verify: `tail -1 "$RUN_DIR/evidence/tc-2704-render.txt"` prints `exit=0` with no drift line  

**Cleanup**: none; the case writes only evidence.

## Observed (2026-11-01)

1. `grep -c "celestia final-save"` printed `7`: each of the seven sections ends with the command.
2. `grep -c "celestia wiki propose"` printed `5`: the PO, Architect, DM, Review Lead and Operations
   Director name the Wiki Proposal.
3. `grep -c "Lab Wiki"` printed `3`: the Delivery Manager has "Every Lab Wiki", and the Dev and App
   Validator have "Your Lab Wiki" with `celestia wiki write`.
4. `uv run --no-project tools/render_agent_commands.py --check` printed nothing and exited 0: the
   generated command block was untouched.
