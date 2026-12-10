#!/bin/zsh
# TC-9.19-01 fixture: deploy the 9.19 runtime, seed the plan with no ready Story, clear the Factory
# state, start the five-Role court and seed one unacked App Validator -> DM item for scenario 1.
# Run in the guest GUI session:
#   sudo launchctl asuser 501 sudo -u admin zsh -ilc "zsh ~/celestia-factory/tests/uat/run/2026-12-07-03/fixture/setup.sh"
set -eo pipefail

PRODUCT="$HOME/uat/celestia-factory-test"
FACTORY="$HOME/celestia-factory"
FH="$HOME/.celestia/bmad-labs-celestia-factory-test"
FIXTURE="$FACTORY/tests/uat/run/2026-12-07-01/fixture"
CRED="/tmp/gh-cred.sh"

echo "== 0. stop the court and clear its worktrees =="
cd "$PRODUCT"
"$FH/bin/celestia" stop 2>/dev/null || true
rm -rf "$FH/gate" "$FH/work"
git worktree prune
git -c credential.helper= -c credential.helper="$CRED" push -q origin --delete factory/state 2>/dev/null || true
git branch -D factory/state 2>/dev/null || true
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
sed -i '' 's/^budget_usd_per_day = .*/budget_usd_per_day = 250.0                      # raised for the 9.19 UAT and journey/' \
      .factory-runtime/config/factory.toml
git add .factory-runtime/celestia .factory-runtime/VERSION .factory-runtime/config/factory.toml
git diff --cached --quiet || git commit -q -m "chore: deploy the 9.19 runtime under test"
git -c credential.helper= -c credential.helper="$CRED" push -q origin main

echo "== 2. staging: seed the plan with no ready Story =="
git switch -q staging
git reset -q --hard origin/staging
cp "$FIXTURE/factory-plan.yaml" .ai-aftifacts/implementation-artifacts/factory-plan.yaml
cp "$FIXTURE/stories.yaml" .ai-aftifacts/specs/spec-todo-cli/stories.yaml
cp "$FIXTURE/stories/"*.md .ai-aftifacts/specs/spec-todo-cli/stories/
for f in .ai-aftifacts/specs/spec-todo-cli/stories/4-count.md \
         .ai-aftifacts/specs/spec-todo-cli/stories/5-clear.md \
         .ai-aftifacts/specs/spec-todo-cli/stories/6-stats.md; do
  sed -i '' "s/^status: 'ready-for-dev'/status: 'done'/" "$f"
done
git add .ai-aftifacts
git diff --cached --quiet || git commit -q -m "test: no ready Story for TC-9.19-01"
git -c credential.helper= -c credential.helper="$CRED" push -q origin staging

echo "== 3. start the court on the deployed runtime =="
git switch -q main
"$FH/bin/celestia" start .ai-aftifacts/planning-artifacts

echo "== 4. seed the DM's unacked App Validator item =="
STATE="$FH/gate/state/.factory"
mkdir -p "$STATE/agents/delivery-manager"
NOW="$(date -u +%Y-%m-%dT%H:%M:%S.000Z)"
printf '%s\n' "{\"id\":\"0199a6f0-0701-7000-8000-000000000901\",\"time\":\"$NOW\",\"agent\":\"lab-1-validator\",\"kind\":\"inbox.item\",\"request_id\":\"uat:9-19:s1:seeded\",\"to\":\"delivery-manager\",\"item\":\"message\",\"ref\":\"0199a6f0-0100-7000-8000-000000000100\",\"summary\":\"todo-cli.4 passed validation at d049ace9; the Review Lead has no request yet.\"}" \
  >> "$STATE/agents/delivery-manager/inbox.jsonl"
echo "seeded $STATE/agents/delivery-manager/inbox.jsonl at $NOW"
echo "== setup done =="
