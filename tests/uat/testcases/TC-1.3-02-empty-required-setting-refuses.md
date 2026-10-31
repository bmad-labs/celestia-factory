# TC-1.3-02: An empty required setting refuses the load with CF604

Proves Story 1.3 acceptance criterion 2. The User leaves `github_app_id` at `""`. The load refuses before any
schema type check, fails with `CF604`, and the message names the key, so the User knows exactly what to fill.

**Host / environment**: a scratch product repo at `$RUN_DIR/product-1-3-02`, installed with the `node` preset; the
code at `$PROJECT_ROOT/runtime`; a driver script at `$RUN_DIR/tc-1-3-02.py`; commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] The tool check passes on this Mac (verify: `cd "$PROJECT_ROOT" && uv run --no-project runtime/celestia/apps/cli_app.py install-check | tail -1` prints `All 5 tools pass.`)
- [ ] `node` and `uv` are on `PATH` (verify: `command -v node && command -v uv` prints two paths)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.3-02: An empty User key fails with CF604 and names the key

**Priority**: Critical
**Design Ref**: `01-project-structure/error-codes.md` `CF604 CONFIG_MISSING` row; `06-data-modeling/factory-config.schema.json` `required` and `github_app_id`; code `_check_required_keys_filled` (`runtime/celestia/shared/config/load_config.py:79`)

**Given** a product repo whose required keys are filled except `github_app_id`, which is `""` — verify: the block prints `fixture ok`  
```bash
mkdir -p "$RUN_DIR/product-1-3-02"
cd "$RUN_DIR/product-1-3-02"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack node > "$RUN_DIR/evidence/tc-1-3-02-install.out" 2>&1
config="$RUN_DIR/product-1-3-02/.factory-runtime/config"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config/factory.toml"
echo "fixture ok"
```
**And** `github_app_id` holds `""` — verify: `grep -cE '^github_app_id = ""' "$RUN_DIR/product-1-3-02/.factory-runtime/config/factory.toml"` prints `1`  
**And** the schema wants an integer there, so a type check would also fail — verify: `grep -A1 '^    "github_app_id": {' "$PROJECT_ROOT/runtime/celestia/shared/config/schemas/factory-config.schema.json" | grep -c '"type": "integer"'` prints `1`  

**When** the loader reads the config folder  
```bash
cat > "$RUN_DIR/tc-1-3-02.py" <<'PY'
import os
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.load_config import ConfigError, load_config

try:
    load_config(Path(os.environ["CONFIG_DIR"]), JsonschemaValidator())
except ConfigError as error:
    print(f"{error.error_code.code}|{error.message}")
else:
    print("no error")
PY
cd "$PROJECT_ROOT"
CONFIG_DIR="$RUN_DIR/product-1-3-02/.factory-runtime/config" \
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-3-02.py" \
  > "$RUN_DIR/evidence/tc-1-3-02.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-3-02.out"
```

**Then** the load refuses with `CF604` and a message that names the file and the key — verify: `head -1 "$RUN_DIR/evidence/tc-1-3-02.out"` prints `CF604|factory.toml: required settings are empty: github_app_id`  
**And** the refusal is the empty-key check, not the schema type check — verify: `grep -c 'is not of type' "$RUN_DIR/evidence/tc-1-3-02.out"` prints `0`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product-1-3-02"
rm -f "$RUN_DIR/tc-1-3-02.py" "$RUN_DIR/evidence/tc-1-3-02.out" "$RUN_DIR/evidence/tc-1-3-02-install.out"
```
