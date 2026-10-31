# TC-1.3-01: The installed settings load as one typed Config

Proves Story 1.3 acceptance criterion 1. A product repo installed by Story 1.2, with the six User settings filled,
loads through `shared/config/` into a `Config` that carries the typed values of `factory.toml`, the seven Profiles,
the active Term Set and the five Quality Contract checks.

**Host / environment**: a scratch product repo at `$RUN_DIR/product-1-3-01`, installed with the `node` preset; the
code at `$PROJECT_ROOT/runtime`; a driver script at `$RUN_DIR/tc-1-3-01.py`; commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] The tool check passes on this Mac (verify: `cd "$PROJECT_ROOT" && uv run --no-project runtime/celestia/apps/cli_app.py install-check | tail -1` prints `All 5 tools pass.`)
- [ ] `node` and `uv` are on `PATH` (verify: `command -v node && command -v uv` prints two paths)
- [ ] The schema copy ships with the code (verify: `test -f "$PROJECT_ROOT/runtime/celestia/shared/config/schemas/factory-config.schema.json" && echo schemas` prints `schemas`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.3-01: Filled settings load with their typed values

**Priority**: Critical
**Design Ref**: `01-project-structure/configuration.md` "`factory.toml` — User settings" and "`profiles/<role>.toml` — Agent Profiles"; `06-data-modeling/factory-config.schema.json`, `profile.schema.json`, `term-set.schema.json`, `quality.schema.json`; code `load_config` (`runtime/celestia/shared/config/load_config.py:38`)

**Given** a product repo installed with the `node` preset and the six required keys filled — verify: the block prints `fixture ok`  
```bash
mkdir -p "$RUN_DIR/product-1-3-01"
cd "$RUN_DIR/product-1-3-01"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack node > "$RUN_DIR/evidence/tc-1-3-01-install.out" 2>&1
config="$RUN_DIR/product-1-3-01/.factory-runtime/config"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config/factory.toml"
echo "fixture ok"
```
**And** no required key is still empty — verify: `grep -cE '^(budget_usd_per_day|user_priorities_path|user_github_login|github_app_id|github_installation_id|board_project_number) = ""' "$RUN_DIR/product-1-3-01/.factory-runtime/config/factory.toml"` prints `0`  

**When** the loader reads `.factory-runtime/config/`  
```bash
cat > "$RUN_DIR/tc-1-3-01.py" <<'PY'
import os
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.load_config import load_config
from celestia.shared.domain.enums.role import Role

config = load_config(Path(os.environ["CONFIG_DIR"]), JsonschemaValidator())
po_profile = config.profiles[Role.PO]
print(
    len(config.profiles),
    len(config.quality_checks),
    config.factory.max_labs,
    config.factory.github_app_id,
    config.factory.app_start_command,
    po_profile.model,
    po_profile.effort,
    config.term_set.name,
    config.quality_checks[0].command,
)
PY
cd "$PROJECT_ROOT"
CONFIG_DIR="$RUN_DIR/product-1-3-01/.factory-runtime/config" \
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-3-01.py" \
  > "$RUN_DIR/evidence/tc-1-3-01.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-3-01.out"
```

**Then** the load succeeds — verify: `tail -1 "$RUN_DIR/evidence/tc-1-3-01.out"` prints `exit=0`  
**And** it returns the seven Profiles, the five checks, the integer User keys, the `po` Profile, the active Term Set and the node preset command — verify: `head -1 "$RUN_DIR/evidence/tc-1-3-01.out"` prints `7 5 5 123456 npm run dev claude-opus-5-5 high teyvat npm run lint`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product-1-3-01"
rm -f "$RUN_DIR/tc-1-3-01.py" "$RUN_DIR/evidence/tc-1-3-01.out" "$RUN_DIR/evidence/tc-1-3-01-install.out"
```
