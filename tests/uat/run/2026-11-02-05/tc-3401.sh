#!/bin/bash
# TC-3.4-01 as written in the case file, run under bash (the case uses `for path in ...`, which
# overwrites PATH under zsh).
set +e
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
export PRODUCT_ROOT="$HOME/uat/celestia-factory-test"
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export RUN_DIR="$HOME/uat/run/2026-11-02-05"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
cd "$PRODUCT_ROOT" || exit 1

echo "=== GIVEN: file list"
{
  for path in README.md .gitignore .github/workflows .github/pull_request_template.md .github/PULL_REQUEST_TEMPLATE; do
    test -e "$path" && echo "$path yes" || echo "$path no"
  done
  grep -E '^app_start_command' .factory-runtime/config/factory.toml
} > "$RUN_DIR/evidence/tc-3401-files.txt"
cat "$RUN_DIR/evidence/tc-3401-files.txt"

echo "=== WHEN: celestia start"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-3401-start.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3401-start.out"
tail -1 "$RUN_DIR/evidence/tc-3401-start.out"

echo "=== THEN: record count"
wc -l < "$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl"

echo "=== THEN: records tail"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" \
  records tail --record readiness --n 1 > "$RUN_DIR/evidence/tc-3401-tail.json" 2>&1
cat "$RUN_DIR/evidence/tc-3401-tail.json"

echo "=== THEN: sha vs staging"
python3 -c "import json;print(json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline())['sha'])"
git -C "$FACTORY_HOME/gate" rev-parse refs/remotes/origin/staging

echo "=== THEN: trigger, previous, merge_pr"
python3 -c "import json;r=json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline());print(r['trigger'], 'previous' in r, 'merge_pr' in r)"

echo "=== THEN: grade and failed_checks"
python3 -c "import json;r=json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline());print(r['grade']);print(r['failed_checks'])"

echo "=== THEN: runner log"
grep 'readiness of' "$FACTORY_HOME"/logs/runner.*.log | tail -1
