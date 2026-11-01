# TC-2.9-05: Every Role skill gives the contacts rule, and the generated block is untouched

Proves Story 2.9 acceptance criterion 3: each Role skill tells the Agent to message only its contacts and never
to reply to a runner doorbell, and the generated command block still matches `_api.json`, so the renderer's
`--check` reports no drift.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-13`).

**Host / environment**: the Factory checkout. No runner is needed: the case reads the skill files the installer
copies to `.claude/skills/factory-*/` and runs the design renderer.

## Preconditions

- [ ] The seven Role skills exist (verify: `ls "$PROJECT_ROOT"/skills/factory-*/SKILL.md | wc -l` prints `7`)
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-2.9-05: The line is in every Role skill, the command block is generated

**Priority**: High
**Design Ref**: `01-project-structure/modules.md` "The Role skills live in this repo under `skills/factory-<role>/SKILL.md`"; `05-claude-code-integration/wake.md` doorbell; `03-ingress-api/agent-commands.md`

**Given** the seven Role skills and the design the renderer reads  
**When** each skill is read for the contacts rule and the doorbell rule, and the renderer checks the command block  
```bash
for skill in "$PROJECT_ROOT"/skills/factory-*/SKILL.md; do
  printf '%s contacts=%s doorbell=%s\n' \
    "$(basename "$(dirname "$skill")")" \
    "$(grep -c 'Message only the Agents in your contacts list' "$skill")" \
    "$(grep -c 'reply to a runner doorbell' "$skill")" \
    >> "$RUN_DIR/evidence/tc-2905-skills.txt"
done
uv run --no-project "$PROJECT_ROOT/tools/render_agent_commands.py" --check \
  > "$RUN_DIR/evidence/tc-2905-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-2905-render.txt"
```  
**Then** every skill names both rules once — verify: `cat "$RUN_DIR/evidence/tc-2905-skills.txt"` prints seven lines, each `contacts=1 doorbell=1`  
**And** the renderer reports no drift — verify: `tail -1 "$RUN_DIR/evidence/tc-2905-render.txt"` prints `exit=0`  
**And** the two sentences are one line outside the generated block — verify: `grep -n -A1 "contacts list" "$PROJECT_ROOT"/skills/factory-po/SKILL.md` names `.factory/contacts.json` and `runner doorbell`, between the boot text and `<!-- commands:start -->`  

**Cleanup**: none; the case reads the checkout and writes only its evidence.

## Observed (2026-11-01)

1. Each of the seven skills holds one line: "Message only the Agents in your contacts list (`may_message` in
   `.factory/contacts.json`). Never reply to a runner doorbell." The line sits after the `SendMessage` sentence
   and outside `<!-- commands:start --> … <!-- commands:end -->`.
2. `tools/render_agent_commands.py --check` exited 0 and printed nothing: the command block still matches
   `_api.json`, so the hand-written line did not disturb it.
3. `.claude/skills/factory-*/` is not edited here; the installer copies `skills/`, as `.claude/skills/` is
   installed material.
