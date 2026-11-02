#!/bin/bash
# TC-3.4-01, the case's blocks as written. Only the harness variables the case assumes are set here.
export RUN_DIR="$HOME/celestia-factory/tests/uat/run/2026-11-02-06"
export PRODUCT_ROOT="$HOME/uat/celestia-factory-test"
# A non-interactive SSH shell starts with /usr/bin:/bin:/usr/sbin:/sbin, so Homebrew's `uv` is absent.
# This is the harness PATH (AGENTS.md section 15's toolchain), not part of the case text.
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
set -o pipefail

echo "=== Given"
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
cd "$PRODUCT_ROOT"
{
  for item in README.md .gitignore .github/workflows .github/pull_request_template.md .github/PULL_REQUEST_TEMPLATE; do
    test -e "$item" && echo "$item yes" || echo "$item no"
  done
  grep -E '^app_start_command' .factory-runtime/config/factory.toml
} > "$RUN_DIR/evidence/tc-3401-files.txt"
cat "$RUN_DIR/evidence/tc-3401-files.txt"

echo "=== When"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-3401-start.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3401-start.out"
tail -1 "$RUN_DIR/evidence/tc-3401-start.out"

echo "=== Then: one record"
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
wc -l < "$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl"

echo "=== Then: the runner serves the record name"
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-3401-sessions.json"
echo $$ > "$RUN_DIR/evidence/tc-3401-tail-pid.txt"
SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-9-dev dev "Lab 9 Dev" > /dev/null
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" \
  records tail --record readiness --n 1 > "$RUN_DIR/evidence/tc-3401-tail.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3401-tail.json"
cat "$RUN_DIR/evidence/tc-3401-tail.json"

echo "=== Then: sha"
python3 -c "import json;print(json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline())['sha'])"
git -C "$FACTORY_HOME/gate" rev-parse refs/remotes/origin/staging

echo "=== Then: trigger"
python3 -c "import json;r=json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline());print(r['trigger'], 'previous' in r, 'merge_pr' in r)"

echo "=== Then: failed_checks and grade"
python3 -c "import json;r=json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline());print(r['grade']);print(r['failed_checks'])"
cp "$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl" "$RUN_DIR/evidence/tc-3401-readiness.jsonl"

echo "=== Then: runner log"
grep 'readiness of' "$FACTORY_HOME"/logs/runner.*.log | tail -1

echo "=== Cleanup"
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
cp "$RUN_DIR/evidence/tc-3401-sessions.json" "$FACTORY_HOME/registry/sessions.json"
grep -c 'lab-9-dev' "$FACTORY_HOME/registry/sessions.json"
