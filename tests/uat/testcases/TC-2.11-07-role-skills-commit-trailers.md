# TC-2.11-07: every Role skill adds the two commit trailers and no `Co-authored-by`

Proves Story 2.11 acceptance criterion 4: a Role skill tells its Agent to add `Factory-Agent: <fixed id>` and
`Factory-Role: <role>` to every commit, and never a `Co-authored-by` line; the generated command block stays
as the renderer wrote it.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: the checkout's `skills/factory-*/SKILL.md`; the renderer runs from the repo root.

## Preconditions

- [ ] The seven Role skills exist (verify: `ls -d "$PROJECT_ROOT"/skills/factory-*` prints seven folders)

---

### TC-2.11-07: the seven skills carry the trailers and the block is clean

**Priority**: High
**Design Ref**: AD-14 "Commits"; `04-egress-api/git.md` "`done` commit"; D19

**Given** the seven Role skills and the command renderer  
**When** the commit section of each skill and the renderer's drift check are read  
```bash
. "$RUN_DIR/env.sh"
for skill in "$PROJECT_ROOT"/skills/factory-*/SKILL.md; do
  name=$(basename "$(dirname "$skill")")
  role=${name#factory-}
  printf '%s section=%s agent=%s role=%s ban=%s mentions=%s\n' "$name" \
    "$(grep -c '^## Commit trailers' "$skill")" \
    "$(grep -c 'Factory-Agent: \$FACTORY_AGENT_ID' "$skill")" \
    "$(grep -c "Factory-Role: $role" "$skill")" \
    "$(grep -c 'add no `Co-authored-by` trailer' "$skill")" \
    "$(grep -c 'Co-authored-by' "$skill")"
done > "$RUN_DIR/evidence/tc-21107-skills.txt"
uv run --no-project "$PROJECT_ROOT/tools/render_agent_commands.py" --check \
  > "$RUN_DIR/evidence/tc-21107-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-21107-render.txt"
```
**Then** all seven skills hold one commit section, the fixed-id trailer and their own Role trailer — verify: `grep -c 'section=1 agent=1 role=1' "$RUN_DIR/evidence/tc-21107-skills.txt"` prints `7`  
**And** each skill forbids a `Co-authored-by` trailer — verify: every line ends `ban=1 mentions=1` (named once, in the ban)  
**And** the generated command block is untouched — verify: `tail -1 "$RUN_DIR/evidence/tc-21107-render.txt"` prints `exit=0` and the file holds no drift line  

**Cleanup**:
```bash
true
```

## Observed

1. All seven skills reported `section=1 agent=1 role=1 no_coauthor=0`.
2. Each section reads: `git commit --trailer "Factory-Agent: $FACTORY_AGENT_ID" --trailer "Factory-Role:
   <role>"`, with the skill's own role: `po`, `architect`, `delivery-manager`, `review-lead`,
   `operations-director`, `dev`, `validator`.
3. `tools/render_agent_commands.py --check` exited `0` and printed nothing.
