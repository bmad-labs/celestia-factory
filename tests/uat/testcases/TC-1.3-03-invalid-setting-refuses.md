# TC-1.3-03: Invalid settings refuse the load with CF608

Proves Story 1.3 acceptance criterion 1, second clause, and criterion 4. Two settings the User can write are
refused: a post-MVP switch set to `true`, and an unknown key. Each refusal fails with `CF608` and a message that
names the file and what is wrong.

**Host / environment**: a scratch product repo at `$RUN_DIR/product-1-3-03`, installed with the `node` preset; a
pristine copy of its config at `$RUN_DIR/config-1-3-03b`; the code at `$PROJECT_ROOT/runtime`; driver scripts under
`$RUN_DIR`; commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] The tool check passes on this Mac (verify: `cd "$PROJECT_ROOT" && uv run --no-project runtime/celestia/apps/cli_app.py install-check | tail -1` prints `All 5 tools pass.`)
- [ ] `node` and `uv` are on `PATH` (verify: `command -v node && command -v uv` prints two paths)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.3-03: A post-MVP switch refuses the load

**Priority**: High
**Design Ref**: `01-project-structure/error-codes.md` `CF608 CONFIG_INVALID` row; `01-project-structure/configuration.md` `allow_main_merge` row "[POST-MVP]"; code `_check_post_mvp_switches_off` (`runtime/celestia/shared/config/load_config.py:92`)

**Given** a product repo with the required keys filled, a pristine config copy, and `allow_main_merge = true` — verify: the block prints `fixture ok`  
```bash
mkdir -p "$RUN_DIR/product-1-3-03"
cd "$RUN_DIR/product-1-3-03"
node "$PROJECT_ROOT/installer/cli.mjs" install --stack node > "$RUN_DIR/evidence/tc-1-3-03-install.out" 2>&1
config="$RUN_DIR/product-1-3-03/.factory-runtime/config"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config/factory.toml"
rm -rf "$RUN_DIR/config-1-3-03b"
cp -R "$config" "$RUN_DIR/config-1-3-03b"
sed -i '' -E 's/^allow_main_merge = false/allow_main_merge = true/' "$config/factory.toml"
cat > "$RUN_DIR/tc-1-3-03.py" <<'PY'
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
echo "fixture ok"
```
**And** the switch is `true` in the config under test — verify: `grep -cE '^allow_main_merge = true' "$RUN_DIR/product-1-3-03/.factory-runtime/config/factory.toml"` prints `1`  

**When** the loader reads that config folder  
```bash
cd "$PROJECT_ROOT"
CONFIG_DIR="$RUN_DIR/product-1-3-03/.factory-runtime/config" \
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-3-03.py" \
  > "$RUN_DIR/evidence/tc-1-3-03.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-3-03.out"
```

**Then** the load refuses with `CF608` — verify: `head -1 "$RUN_DIR/evidence/tc-1-3-03.out"` prints `CF608|factory.toml: allow_main_merge is post-MVP; the MVP needs false`  
**And** the message says the switch is post-MVP — verify: `grep -c 'post-MVP' "$RUN_DIR/evidence/tc-1-3-03.out"` prints `1`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1-3-03.out"
```

---

### TC-1.3-03b: An unknown key refuses the load

**Priority**: High
**Design Ref**: `01-project-structure/error-codes.md` `CF608 CONFIG_INVALID` row; `06-data-modeling/factory-config.schema.json` `additionalProperties`; code `_validate` (`runtime/celestia/shared/config/load_config.py:107`)

**Given** the pristine config copy from scenario 03 — verify: `grep -cE '^allow_main_merge = false' "$RUN_DIR/config-1-3-03b/factory.toml"` prints `1`  
**And** the loader driver from scenario 03 is present — verify: `test -f "$RUN_DIR/tc-1-3-03.py" && echo driver` prints `driver`  

**When** the User adds a key the schema does not know, and the loader reads the folder  
```bash
printf 'budget = 5\n' >> "$RUN_DIR/config-1-3-03b/factory.toml"
cd "$PROJECT_ROOT"
CONFIG_DIR="$RUN_DIR/config-1-3-03b" \
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-3-03.py" \
  > "$RUN_DIR/evidence/tc-1-3-03b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-3-03b.out"
```

**Then** the load refuses with `CF608` — verify: `head -1 "$RUN_DIR/evidence/tc-1-3-03b.out" | cut -d'|' -f1` prints `CF608`  
**And** the message names `factory.toml` and the unknown key — verify: `head -1 "$RUN_DIR/evidence/tc-1-3-03b.out" | grep -c "^CF608|factory.toml: .*'budget'"` prints `1`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product-1-3-03" "$RUN_DIR/config-1-3-03b"
rm -f "$RUN_DIR/tc-1-3-03.py" "$RUN_DIR/evidence/tc-1-3-03.out" "$RUN_DIR/evidence/tc-1-3-03b.out" "$RUN_DIR/evidence/tc-1-3-03-install.out"
```
