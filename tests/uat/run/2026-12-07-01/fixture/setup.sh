#!/bin/zsh
# TC-9.20-01 fixture: deploy the runtime under test, seed three small Stories, clear the Factory
# state and start the court. Run in the guest GUI session:
#   sudo launchctl asuser 501 sudo -u admin zsh -ilc "~/celestia-factory/tests/uat/run/2026-12-07-01/fixture/setup.sh"
set -eo pipefail

PRODUCT="$HOME/uat/celestia-factory-test"
FACTORY="$HOME/celestia-factory"
FH="$HOME/.celestia/bmad-labs-celestia-factory-test"
FIXTURE="$FACTORY/tests/uat/run/2026-12-07-01/fixture"
CRED="/tmp/gh-cred.sh"

echo "== 0. stop the court and clear its worktrees =="
"$FH/bin/celestia" stop 2>/dev/null || true
cd "$PRODUCT"
rm -rf "$FH/gate" "$FH/work"
git worktree prune
rm -rf "$FH/registry/doorbell" "$FH/registry/locks"
rm -f "$FH/registry/sessions.json" "$FH/registry/health.json" "$FH/registry/stop.json" \
      "$FH/registry/runner.sock" "$FH/registry/runner.lock"

echo "== 1. main: deploy the runtime under test =="
git -c credential.helper= -c credential.helper="$CRED" fetch -q origin
git switch -q main
git reset -q --hard origin/main
rsync -a --delete --exclude __pycache__ --exclude '*.pyc' \
      "$FACTORY/runtime/celestia/" .factory-runtime/celestia/
cp "$FACTORY/runtime/VERSION" .factory-runtime/VERSION
git add .factory-runtime/celestia .factory-runtime/VERSION
git commit -q -m "chore: deploy the 9.20 runtime under test"
git -c credential.helper= -c credential.helper="$CRED" push -q origin main

echo "== 2. staging: seed the three Stories =="
git switch -q staging
git reset -q --hard origin/staging
cp "$FIXTURE/factory-plan.yaml" .ai-aftifacts/implementation-artifacts/factory-plan.yaml
cp "$FIXTURE/stories.yaml" .ai-aftifacts/specs/spec-todo-cli/stories.yaml
cp "$FIXTURE/stories/"*.md .ai-aftifacts/specs/spec-todo-cli/stories/
git add .ai-aftifacts
git commit -q -m "test: seed three small Stories for TC-9.20-01"
git -c credential.helper= -c credential.helper="$CRED" push -q origin staging

echo "== 3. start the court on the deployed runtime =="
git switch -q main
"$FH/bin/celestia" start .ai-aftifacts/planning-artifacts
echo "== setup done =="
