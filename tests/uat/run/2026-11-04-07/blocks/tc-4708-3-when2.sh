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
