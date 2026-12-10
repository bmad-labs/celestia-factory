#!/bin/zsh
# RETRO-9-05 journey fixture: restore the 2026-12-03-journey start, install the 9.15-9.20 branch,
# staging = main, clear the Factory state and start the court.
# Run in the guest GUI session:
#   sudo launchctl asuser 501 sudo -u admin zsh -ilc "zsh ~/celestia-factory/tests/uat/run/2026-12-08-02/fixture/setup.sh"
set -eo pipefail

PRODUCT="$HOME/uat/celestia-factory-test"
FACTORY="$HOME/celestia-factory"
FH="$HOME/.celestia/bmad-labs-celestia-factory-test"
CRED="/tmp/gh-cred.sh"
TGZ="/tmp/celestia-factory-0.1.0.tgz"

echo "== 0. stop the court, delete the run branches, clear the Factory state =="
cd "$PRODUCT"
"$FH/bin/celestia" stop 2>/dev/null || true
git -c credential.helper= -c credential.helper="$CRED" fetch -q origin
# The journey start has 0 open PRs and 0 open issues.
for n in $(gh issue list --state open --json number --jq '.[].number'); do
  gh issue close "$n" --comment "Closed by the journey reset." >/dev/null 2>&1 || true
done
for n in $(gh pr list --state open --json number --jq '.[].number'); do
  gh pr close "$n" --comment "Closed by the journey reset." >/dev/null 2>&1 || true
done
for b in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin \
             | grep -v '^origin/HEAD$' | grep -v '^origin/main$'); do
  git -c credential.helper= -c credential.helper="$CRED" push -q origin --delete "${b#origin/}" 2>/dev/null || true
done
rm -rf "$FH/gate" "$FH/work"
git worktree prune
git branch -D factory/state 2>/dev/null || true
rm -rf "$FH/registry/doorbell" "$FH/registry/locks"
rm -f "$FH/registry/sessions.json" "$FH/registry/health.json" "$FH/registry/stop.json" \
      "$FH/registry/runner.sock" "$FH/registry/runner.lock"

echo "== 1. restore the journey start tree (e359b53) =="
git switch -q main
git reset -q --hard 66be9992
git clean -qfd

echo "== 2. fresh install from the 9.15-9.20 branch =="
npx --yes --package "$TGZ" celestia-factory install --stack python
git add -A
git diff --cached --quiet || git commit -q -m "chore: install Celestia Factory 0.1.0 from the 9.15-9.20 branch"
git -c credential.helper= -c credential.helper="$CRED" push -q -f origin main
git -c credential.helper= -c credential.helper="$CRED" push -q -f origin main:staging

echo "== 3. start the court =="
"$FH/bin/celestia" start .ai-aftifacts/planning-artifacts
echo "== journey setup done =="
