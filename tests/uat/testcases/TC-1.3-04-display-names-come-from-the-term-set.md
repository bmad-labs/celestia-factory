# TC-1.3-04: Display names come from the active Term Set

Proves Story 1.3 acceptance criterion 5. The active Term Set returns the display name for a fixed id: the Teyvat
names on the default install, and the enterprise names after the User switches `active_term_set`. The stored ids are
the same in both cases, so only the text changes.

**Host / environment**: a scratch product repo at `$RUN_DIR/product-1-3-04`, installed with the `node` preset, with
the six required keys filled; a copy of its config at `$RUN_DIR/config-1-3-04b` with `active_term_set = "enterprise"`;
the code at `$PROJECT_ROOT/runtime`; a driver script at `$RUN_DIR/tc-1-3-04.py`; commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] The tool check passes on this Mac (verify: `cd "$PROJECT_ROOT" && uv run --no-project runtime/celestia/apps/cli_app.py install-check | tail -1` prints `All 5 tools pass.`)
- [ ] `node` and `uv` are on `PATH` (verify: `command -v node && command -v uv` prints two paths)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.3-04: The Teyvat Term Set names the fixed ids

**Priority**: Medium
**Design Ref**: `01-project-structure/configuration.md` "`term-sets/<name>.toml` — Term Sets" (FR-37); `06-data-modeling/term-set.schema.json`; code `TermSet.display_name` (`runtime/celestia/shared/domain/entities/config.py:54`)

**Given** a product repo installed with the `node` preset, keys filled, and a copy with the enterprise Term Set — verify: the block prints `fixture ok`  
```bash
mkdir -p "$RUN_DIR/product-1-3-04"
cd "$RUN_DIR/product-1-3-04"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack node > "$RUN_DIR/evidence/tc-1-3-04-install.out" 2>&1
config="$RUN_DIR/product-1-3-04/.factory-runtime/config"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config/factory.toml"
rm -rf "$RUN_DIR/config-1-3-04b"
cp -R "$config" "$RUN_DIR/config-1-3-04b"
sed -i '' -E 's/^active_term_set = "teyvat"/active_term_set = "enterprise"/' "$RUN_DIR/config-1-3-04b/factory.toml"
cat > "$RUN_DIR/tc-1-3-04.py" <<'PY'
import os
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.load_config import load_config

config = load_config(Path(os.environ["CONFIG_DIR"]), JsonschemaValidator())
fixed_ids = [
    "po",
    "architect",
    "delivery-manager",
    "review-lead",
    "operations-director",
    "lab-1-dev",
    "lab-1-validator",
]
print(config.term_set.name, [config.term_set.display_name(fixed_id) for fixed_id in fixed_ids])
PY
echo "fixture ok"
```
**And** the active Term Set is `teyvat` — verify: `grep -cE '^active_term_set = "teyvat"' "$RUN_DIR/product-1-3-04/.factory-runtime/config/factory.toml"` prints `1`  

**When** the loader reads the default config folder  
```bash
cd "$PROJECT_ROOT"
CONFIG_DIR="$RUN_DIR/product-1-3-04/.factory-runtime/config" \
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-3-04.py" \
  > "$RUN_DIR/evidence/tc-1-3-04.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-3-04.out"
```

**Then** the load succeeds — verify: `tail -1 "$RUN_DIR/evidence/tc-1-3-04.out"` prints `exit=0`  
**And** the five shared Roles and the two Lab members get the Teyvat names, while the ids stay fixed — verify: `head -1 "$RUN_DIR/evidence/tc-1-3-04.out"` prints `teyvat ['Nahida', 'Zhongli', 'Domain Keeper', 'Neuvillette', 'Asmoday', 'Domain 1 Dev Agent', 'Domain 1 App Validator']`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1-3-04.out"
```

---

### TC-1.3-04b: The enterprise Term Set renames the same ids

**Priority**: Medium
**Design Ref**: `01-project-structure/configuration.md` "`term-sets/<name>.toml` — Term Sets" (FR-37); `06-data-modeling/term-set.schema.json`; code `TermSet.display_name` (`runtime/celestia/shared/domain/entities/config.py:54`)

**Given** the same config with `active_term_set = "enterprise"` — verify: `grep -cE '^active_term_set = "enterprise"' "$RUN_DIR/config-1-3-04b/factory.toml"` prints `1`  
**And** the driver from scenario 04 is present — verify: `test -f "$RUN_DIR/tc-1-3-04.py" && echo driver` prints `driver`  

**When** the loader reads that config folder  
```bash
cd "$PROJECT_ROOT"
CONFIG_DIR="$RUN_DIR/config-1-3-04b" \
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-3-04.py" \
  > "$RUN_DIR/evidence/tc-1-3-04b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-3-04b.out"
```

**Then** the load succeeds — verify: `tail -1 "$RUN_DIR/evidence/tc-1-3-04b.out"` prints `exit=0`  
**And** the same fixed ids carry the enterprise names — verify: `head -1 "$RUN_DIR/evidence/tc-1-3-04b.out"` prints `enterprise ['Product Owner', 'Solution Architect', 'Delivery Manager', 'Review Lead', 'Operations Director', 'Squad 1 Dev Agent', 'Squad 1 App Validator']`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product-1-3-04" "$RUN_DIR/config-1-3-04b"
rm -f "$RUN_DIR/tc-1-3-04.py" "$RUN_DIR/evidence/tc-1-3-04.out" "$RUN_DIR/evidence/tc-1-3-04b.out" "$RUN_DIR/evidence/tc-1-3-04-install.out"
```
