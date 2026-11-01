# TC-2.6-06: Every Role skill states the evidence rule, and the Lab skills add their Lab Wiki

Proves Story 2.6's last requirement: each of the seven Role skills says that a lesson is proposed with
`celestia wiki propose` and its evidence, the Dev, App Validator and Delivery Manager skills add the Lab
Wiki write, and the generated command block still matches `_api.json`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-19`).

**Host / environment**: the checkout under `$PROJECT_ROOT`; no runner and no scratch home are needed.

## Preconditions

- [ ] The checkout holds the seven Role skills (verify: `ls "$PROJECT_ROOT"/skills/factory-*/SKILL.md`)

---

### TC-2.6-06: Seven skills, one generated block

**Priority**: High
**Design Ref**: `03-ingress-api/agent-commands.md` D19; `01-project-structure/README.md` "Role skills"

**Given** the Role skills in `skills/`  
**When** each `## Wiki` section is read and the renderer's `--check` runs  
```bash
sh -c '
  cd "$PROJECT_ROOT"
  for skill in factory-po factory-architect factory-review-lead factory-operations-director factory-dev factory-validator factory-delivery-manager; do
    echo "== $skill"
    sed -n "/^## Wiki$/,/^## Commit trailers$/p" "skills/$skill/SKILL.md"
  done > "$RUN_DIR/evidence/tc-2606-skills.txt" 2>&1
  uv run --no-project tools/render_agent_commands.py --check > "$RUN_DIR/evidence/tc-2606-render.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2606-render.txt"
'
```
**Then** each of the seven skills holds a `## Wiki` section naming `celestia wiki propose` and the three evidence kinds — verify: `grep -c "celestia wiki propose" "$RUN_DIR/evidence/tc-2606-skills.txt"` prints `7`  
**And** the Dev, App Validator and Delivery Manager skills also name `celestia wiki write` — verify: `grep -c "celestia wiki write" "$RUN_DIR/evidence/tc-2606-skills.txt"` prints `3`  
**And** the generated command block still matches `_api.json` — verify: `tail -1 "$RUN_DIR/evidence/tc-2606-render.txt"` prints `exit=0` with no drift line  

**Cleanup**: none; the case writes only evidence.

## Observed (2026-11-01)

1. All seven skills held the same three-sentence `## Wiki` section, naming `celestia wiki propose`, a
   Decision Record id, an issue the User filed and a merged PR, with `CF101` for a lesson without
   evidence.
2. `factory-dev` and `factory-validator` added "Your Lab's own Wiki is yours to write with
   `celestia wiki write`: name the wiki your Lab id, such as `lab-1`, and the page inside it.";
   `factory-delivery-manager` added "You also write every Lab Wiki directly …".
3. `uv run --no-project tools/render_agent_commands.py --check` printed nothing and exited 0: the
   generated block was untouched.
