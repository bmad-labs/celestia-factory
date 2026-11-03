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
