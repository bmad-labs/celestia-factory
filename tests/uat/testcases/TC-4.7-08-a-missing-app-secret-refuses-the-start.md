# TC-4.7-08: The start's app-env step refuses a missing app secret, and writes `app.env` mode 0600

Proves the Story spec's acceptance criteria 8 and 9
(`spec-4-7-the-app-validator-checks-the-app-like-a-user.md:192-193`), from `configuration.md:24` and AD-22
`:556`: with an `app_env_keys` entry the keychain does not hold, the start's app-env step refuses `CF604`
naming the key and writes no `secrets/app.env`; with the item present under the service
`celestia.<repo>.app-env` and the entry as its account, `secrets/app.env` is mode `0600` and holds one
`NAME=<value>` line per entry.

The step is `LoadAppEnvironmentUseCase`, and the start runs it before any launch
(`start_factory_usecase.py:124`), wired exactly as `runner_app.py:830` wires it. The order, and that a
refusal from it launches nothing, is unit-proved by
`test_start_factory_usecase.py::test_should_load_the_app_environment_before_the_shared_agents_when_every_check_passes`
and `::test_should_refuse_cf604_and_launch_nothing_when_the_app_secrets_cannot_be_loaded`; the runner's own
`control.start` writing the file is unit-proved by
`test_runner_app.py::test_should_write_the_app_env_mode_0600_when_control_start_passes_with_one_app_key`.
This case proves the step itself, with the real config reader, the real macOS keychain and the real file
repository, in a scratch home: the guest's deployed runtime carries no app-env step, and a real
`celestia start` on it would launch five sessions.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), 9/9 checks.

The When blocks now drive the start's loader path in the scratch home instead of `celestia start`, because
the deployed runtime has no such step and a start would launch five sessions. The keychain service is the
scratch home's own `celestia.acme-uat37.app-env`, so no product repo or User keychain item is touched.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, its scratch home `/tmp/cfuat-37/home`, and the guest's own
login keychain under the scratch service `celestia.acme-uat37.app-env`. No window is observed, so the case
needs no `cua-vm` (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  
- [ ] The keychain item this case adds does not exist yet (verify: `security find-generic-password -s celestia.acme-uat37.app-env -a UAT_APP_SECRET -w > /dev/null 2>&1; echo $?` prints `44`)  

---

### TC-4.7-08: the refusal, then the file and its mode

**Priority**: Critical
**Design Ref**: `01-project-structure/configuration.md:23-24`; AD-22 `:555-556`;
`modules/control/usecases/load_app_environment_usecase.py`;
`shared/files/repositories/file_app_env_repository.py`; `04-egress-api/macos-host.md:48`; `epics.md` Story 4.7

**Given** a fresh harness home whose `app_env_keys` names `UAT_APP_SECRET`, and no such keychain item  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4708-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4708-harness.txt"
. "$HARNESS/env.sh"
CONFIG="$FACTORY_HOME/config/factory.toml"
python3 - "$CONFIG" <<'PY'
import re, sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
text = re.sub(r"^app_env_keys = .*$", 'app_env_keys = ["UAT_APP_SECRET"]', text, flags=re.MULTILINE)
open(path, "w", encoding="utf-8").write(text)
PY
security delete-generic-password -s celestia.acme-uat37.app-env -a UAT_APP_SECRET > /dev/null 2>&1 || true
rm -f "$FACTORY_HOME/secrets/app.env"
grep -n '^app_env_keys' "$CONFIG" > "$RUN_DIR/evidence/tc-4708-config.txt"
grep -c '^app_env_keys = \["UAT_APP_SECRET"\]$' "$CONFIG" >> "$RUN_DIR/evidence/tc-4708-config.txt"
cat "$RUN_DIR/evidence/tc-4708-config.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4708-harness.txt"` prints `3`)  
**And** the config names the one key (verify: `tail -1 "$RUN_DIR/evidence/tc-4708-config.txt"` prints `1`)  
**And** no secret file exists (verify: `test ! -e "$FACTORY_HOME/secrets/app.env"; echo $?` prints `0`)  

**When** the start's app-env step runs with that config and no keychain item  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
cat > "$RUN_DIR/tc-4708-loader.py" <<'PY'
import os
from pathlib import Path

from celestia.modules.control.usecases.load_app_environment_usecase import LoadAppEnvironmentUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.macos_keychain_api import MacosKeychainApi
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.shared.files.repositories.file_app_env_repository import FileAppEnvRepository
from celestia.utils.factory_error import FactoryError

home = Path(os.environ["FACTORY_HOME"])
target = LoadAppEnvironmentUseCase(
    TomlConfigRepository(home / "config", JsonschemaValidator()),
    MacosKeychainApi(),
    FileAppEnvRepository(home / "secrets" / "app.env"),
    "acme-uat37",
)
try:
    target.execute()
except FactoryError as error:
    print(f"{error.error_code.code}|{error.message}")
else:
    print("ok")
PY
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" FACTORY_HOME="$FACTORY_HOME" \
  uv run --no-project --python 3.14 --with jsonschema==4.26.0 python "$RUN_DIR/tc-4708-loader.py" \
  > "$RUN_DIR/evidence/tc-4708-load.json" 2> "$RUN_DIR/evidence/tc-4708-load.err"
cat "$RUN_DIR/evidence/tc-4708-load.json" "$RUN_DIR/evidence/tc-4708-load.err"
test -e "$FACTORY_HOME/secrets/app.env"; echo "env_written=$?" > "$RUN_DIR/evidence/tc-4708-env.exit"
cat "$RUN_DIR/evidence/tc-4708-env.exit"
```
**Then** the step refused with `CF604` naming the key — verify: `python3 -c 'import sys; code, _, message = open(sys.argv[1]).read().strip().partition("|"); print(code, "UAT_APP_SECRET" in message)' "$RUN_DIR/evidence/tc-4708-load.json"` prints `CF604 True`  
**And** it wrote no `app.env` — verify: `cat "$RUN_DIR/evidence/tc-4708-env.exit"` prints `env_written=1`  

**When** the item is added with the service `celestia.acme-uat37.app-env` and the account `UAT_APP_SECRET`, and the step runs again  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
security add-generic-password -s celestia.acme-uat37.app-env -a UAT_APP_SECRET \
  -w 'a value with a space' > /dev/null
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" FACTORY_HOME="$FACTORY_HOME" \
  uv run --no-project --python 3.14 --with jsonschema==4.26.0 python "$RUN_DIR/tc-4708-loader.py" \
  > "$RUN_DIR/evidence/tc-4708-load2.json" 2> "$RUN_DIR/evidence/tc-4708-load2.err"
cat "$RUN_DIR/evidence/tc-4708-load2.json" "$RUN_DIR/evidence/tc-4708-load2.err"
stat -f '%Lp' "$FACTORY_HOME/secrets/app.env" > "$RUN_DIR/evidence/tc-4708-mode.txt" 2>&1
cat "$FACTORY_HOME/secrets/app.env" > "$RUN_DIR/evidence/tc-4708-app-env.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4708-mode.txt" "$RUN_DIR/evidence/tc-4708-app-env.txt"
```
**Then** the step answered `ok` — verify: `cat "$RUN_DIR/evidence/tc-4708-load2.json"` prints `ok`  
**And** the file exists with mode `0600` — verify: `cat "$RUN_DIR/evidence/tc-4708-mode.txt"` prints `600`  
**And** it holds one `NAME=<quoted value>` line — verify: `cat "$RUN_DIR/evidence/tc-4708-app-env.txt"` prints `UAT_APP_SECRET='a value with a space'`  
**And** sourcing it exports the value whole — verify: `( set -a; . "$FACTORY_HOME/secrets/app.env"; set +a; printf '%s\n' "$UAT_APP_SECRET" )` prints `a value with a space`  

**Cleanup**:
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
security delete-generic-password -s celestia.acme-uat37.app-env -a UAT_APP_SECRET > /dev/null 2>&1 || true
rm -f "$RUN_DIR/tc-4708-loader.py"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
