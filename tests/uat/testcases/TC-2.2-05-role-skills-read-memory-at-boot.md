# TC-2.2-05: Every Role skill reads the Agent Memory third, between the Handover Note and the User Priorities

Proves the boot-read half of Story 2.2 acceptance criterion 4: each of the seven Role skills names
`celestia memory list` and keeps the spine's read order (AD-1), with the command list still generated from
`_api.json`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-10`).

**Host / environment**: the Factory checkout itself; the seven Role skills under `skills/factory-<role>/`,
which the installer copies to the product's `.claude/skills/`. No runner is needed.

## Preconditions

- [ ] The seven Role skills exist (verify: `ls skills/factory-*/SKILL.md | wc -l` prints `7`)
- [ ] The command-list renderer exists (verify: `test -f tools/render_agent_commands.py`)

---

### TC-2.2-05: The boot order names the Memory read, and the renderer has no drift

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 Boot; `designs/README.md` D19; `03-ingress-api/agent-commands.md`

**Given** the seven Role skills and the generated command lists  
**When** each boot section is read and the renderer is asked for drift  
```bash
python3 - <<'PY' > "$RUN_DIR/evidence/tc-2205-boot-order.txt" 2>&1
from pathlib import Path

for path in sorted(Path("skills").glob("factory-*/SKILL.md")):
    boot = path.read_text(encoding="utf-8").split("## Boot", 1)[1].split("## Commands", 1)[0]
    order = [boot.index(name) for name in ("Handover Note", "Agent Memory", "User Priorities", "Blueprint")]
    memory_line = next(line for line in boot.splitlines() if line.startswith("3. "))
    print(
        f"{path.parent.name}: boot order: {order == sorted(order)}; step 3 names memory list: "
        f"{'celestia memory list' in memory_line}"
    )
PY
uv run --no-project tools/render_agent_commands.py --check
```  
**Then** every Role skill names the Memory read in step 3 — verify: all seven lines of `$RUN_DIR/evidence/tc-2205-boot-order.txt` end with `step 3 names memory list: True`  
**And** the read order stays Handover Note, Agent Memory, User Priorities, Blueprint terms — verify: the same seven lines each carry `boot order: True`  
**And** the generated command block is not hand-edited — verify: `render_agent_commands.py --check` prints nothing and exits 0  
**And** each Role's generated command list holds `memory list` — verify: `grep -c "memory list" skills/factory-*/SKILL.md` prints `2` for every Role, the boot step and the list  

**Cleanup**:
```bash
# nothing outside this run's folder was written: the case only reads the skills and the renderer
```
