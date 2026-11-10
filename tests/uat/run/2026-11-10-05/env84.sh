export PROJECT_ROOT="/Users/admin/celestia-factory"
export FACTORY_HOME="/Users/admin/celestia-factory/tests/uat/run/2026-11-10-05/home"
celestia() { FACTORY_HOME="$FACTORY_HOME" uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" "$@"; }
