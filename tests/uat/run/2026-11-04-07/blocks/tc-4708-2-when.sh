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
