# TC-2.1-04: Each Role skill lists only its Role's commands and carries the boot order

Proves Story 2.1 acceptance criterion 4 on the seven Role skills of the repo: each one lists exactly the
commands `agent-commands.md` gives its Role and no other, and its boot section reads the User Priorities
and the Blueprint's terms in the spine order — Handover Note, Agent Memory, User Priorities, Blueprint
terms — and tells the Agent to use those terms the same way everywhere (FR-28).

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-08`).

**Host / environment**: the Factory checkout. No runner, no session, no token.

## Preconditions

- [ ] The seven Role skills exist (verify: `ls -d "$PROJECT_ROOT"/skills/factory-*/ | wc -l` prints `7`, `factory` excluded)
- [ ] Each skill holds one command block (verify: `grep -c "commands:start" "$PROJECT_ROOT"/skills/factory-*/SKILL.md` prints `1` seven times)

---

### TC-2.1-04: Seven skills, seven command lists, one boot order

**Priority**: High
**Design Ref**: `03-ingress-api/agent-commands.md` "Commands per Role (D19)"; `ARCHITECTURE-SPINE.md` AD-1 "Boot"; PRD FR-28; `designs/README.md` D19

**Given** the Role table of `agent-commands.md`, generated from `_api.json`  
**When** each Role skill's command block is compared with that Role's list  
```bash
python3 - "$RUN_DIR" <<'PY' | tee "$RUN_DIR/evidence/tc-2104-skills.txt"
import json, os, re
from pathlib import Path
design = Path(os.environ["PROJECT_ROOT"]) / (
    ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    "/designs/03-ingress-api/_api.json"
)
api = json.loads(design.read_text())
roles = {
    "po": "factory-po",
    "architect": "factory-architect",
    "delivery-manager": "factory-delivery-manager",
    "review-lead": "factory-review-lead",
    "operations-director": "factory-operations-director",
    "dev": "factory-dev",
    "validator": "factory-validator",
}
for role, skill in roles.items():
    text = (Path(os.environ["PROJECT_ROOT"]) / "skills" / skill / "SKILL.md").read_text()
    block = re.search(r"<!-- commands:start -->\n(.*?)\n<!-- commands:end -->", text, re.S).group(1)
    listed = re.findall(r"`([^`]+)`", block)
    expected = [m["command"].removeprefix("celestia ") for m in api if role in m["callers"]]
    boot = text.split("## Boot")[1].split("## Commands")[0]
    order = [boot.index(name) for name in ("Handover Note", "Agent Memory", "User Priorities", "Blueprint")]
    print(
        role,
        "commands:", listed == expected,
        "count:", len(listed),
        "boot order:", order == sorted(order),
        "user_priorities_path:", "user_priorities_path" in boot,
        "FR-28:", "FR-28" in text,
        "one list:", text.count("<!-- commands:start -->") == 1,
    )
PY
```  
**Then** every Role lists exactly its own commands and no other — verify: every line of `tc-2104-skills.txt` prints `commands: True`  
**And** the counts are the design's 22, 22, 28, 25, 25, 23 and 24 — verify: `awk '{print $1, $3}' "$RUN_DIR/evidence/tc-2104-skills.txt"` prints `po 22`, `architect 22`, `delivery-manager 28`, `review-lead 25`, `operations-director 25`, `dev 23`, `validator 24`  
**And** the boot section reads Handover Note, Agent Memory, User Priorities and Blueprint terms in that order — verify: every line prints `boot order: True`  
**And** it names `user_priorities_path` and FR-28 — verify: every line prints `user_priorities_path: True FR-28: True`  
**And** each skill holds one command list only — verify: every line prints `one list: True`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-2104-skills.txt"
```

## Observed (2026-11-01)

All seven skills matched the API: `po` 22, `architect` 22, `delivery-manager` 28, `review-lead` 25,
`operations-director` 25, `dev` 23, `validator` 24 commands, each in `_api.json` order. Every boot section
named the four reads in the spine order, named `user_priorities_path`, and carried FR-28.
