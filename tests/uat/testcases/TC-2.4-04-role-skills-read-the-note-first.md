# TC-2.4-04: Every Role skill reads the Handover Note first at boot

Proves Story 2.4 acceptance criterion 2 on the seven Role skills of the repo: step 1 of the boot section reads
the latest Handover Note, before any other read, and the generated command block still comes from `_api.json`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-11`).

**Host / environment**: the Factory checkout itself; the seven Role skills under `skills/factory-<role>/`,
which the installer copies to the product's `.claude/skills/`. No runner is needed.

## Preconditions

- [ ] The seven Role skills exist (verify: `ls skills/factory-*/SKILL.md | wc -l` prints `7`)
- [ ] The command-list renderer exists (verify: `test -f tools/render_agent_commands.py`)

---

### TC-2.4-04: The boot order starts at the Handover Note, and the renderer has no drift

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-1 Boot; `designs/README.md` D19; `03-ingress-api/agent-commands.md`

**Given** the seven Role skills and the generated command lists  
**When** each boot section is read and the renderer is asked for drift  
```bash
python3 - <<'PY' > "$RUN_DIR/evidence/tc-2404-boot-order.txt" 2>&1
from pathlib import Path

for path in sorted(Path("skills").glob("factory-*/SKILL.md")):
    boot = path.read_text(encoding="utf-8").split("## Boot", 1)[1].split("## Commands", 1)[0]
    order = [boot.index(name) for name in ("Handover Note", "Agent Memory", "User Priorities", "Blueprint")]
    first_line = next(line for line in boot.splitlines() if line.startswith("1. "))
    print(
        f"{path.parent.name}: boot order: {order == sorted(order)}; step 1 reads the note: "
        f"{'celestia records tail --record handover --n 1' in first_line}"
    )
PY
uv run --no-project tools/render_agent_commands.py --check
```  
**Then** every Role skill reads the Handover Note in step 1 — verify: all seven lines of `$RUN_DIR/evidence/tc-2404-boot-order.txt` end with `step 1 reads the note: True`  
**And** the read order stays Handover Note, Agent Memory, User Priorities, Blueprint terms — verify: the same seven lines each carry `boot order: True`  
**And** the Agent Memory read is now step 2, the Handover Note having taken step 1 — verify: `grep -c "^2. Read your Agent Memory: run \`celestia memory list\`" skills/factory-*/SKILL.md` prints `1` for every Role  
**And** the generated command block is not hand-edited — verify: `render_agent_commands.py --check` prints nothing and exits 0  
**And** each Role's generated command list holds `handover write` — verify: `grep -c "handover write" skills/factory-*/SKILL.md` prints `2` for every Role, the boot note and the list

**Cleanup**:
```bash
# nothing outside this run's folder was written: the case only reads the skills and the renderer
```

## Observed (2026-11-01)

1. All seven boot sections read `1. Read your Handover Note first, before anything else: run
   celestia records tail --record handover --n 1 …`; the four reads kept the spine's order and the Agent
   Memory read moved to step 2.
2. `tools/render_agent_commands.py --check` printed nothing and exited 0: the command block is still the
   renderer's, and every Role's list holds `handover write`.
