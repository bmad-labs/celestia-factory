#!/bin/sh
# Local prep for the Celestia Factory live demo.
#
# Copies the demo Blueprint into the product repo, installs the Factory there, and reports what is still
# missing. It writes no secret and makes no network write: creating the GitHub repo, the App and the
# push stay yours, and the script prints those commands.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
SOURCE="$ROOT/docs/demo/blueprint"
DEMO_REPO=${DEMO_REPO:-"$HOME/Projects/linklet-demo"}

die() {
  printf '%s\n' "$1" >&2
  exit 1
}

printf 'Celestia Factory demo prep\n'
printf 'Product repo: %s\n\n' "$DEMO_REPO"

[ -d "$DEMO_REPO/.git" ] || die "No git repo at $DEMO_REPO. Create it first: mkdir -p \"$DEMO_REPO\" && cd \"$DEMO_REPO\" && git init -b main"

mkdir -p "$DEMO_REPO/.ai-aftifacts"
if [ -e "$DEMO_REPO/.ai-aftifacts/planning-artifacts" ]; then
  printf 'Blueprint: already present, left alone.\n'
else
  cp -R "$SOURCE" "$DEMO_REPO/.ai-aftifacts/planning-artifacts"
  printf 'Blueprint: copied to .ai-aftifacts/planning-artifacts.\n'
fi

remote=$(git -C "$DEMO_REPO" remote get-url origin 2>/dev/null || true)
case "$remote" in
  git@github.com:*) slug=${remote#git@github.com:} ;;
  https://github.com/*) slug=${remote#https://github.com/} ;;
  *) slug="" ;;
esac
slug=${slug%.git}
slug=$(printf '%s' "$slug" | tr '/' '-')

if [ -z "$slug" ]; then
  printf '\nNo github.com origin yet. Create the repo, then run this script again:\n\n'
  printf '  cd "%s"\n' "$DEMO_REPO"
  printf '  git add -A && git commit -m "docs: add the Linklet Blueprint"\n'
  printf '  gh repo create linklet-demo --private --source=. --push\n'
  exit 0
fi

printf 'GitHub slug: %s\n\n' "$slug"
printf 'Installing the Factory...\n\n'
(cd "$DEMO_REPO" && npx celestia-factory install --stack python) || die "Install failed. Read the line above."

CELESTIA="$HOME/.celestia/$slug/bin/celestia"
[ -x "$CELESTIA" ] || die "No celestia command at $CELESTIA. The install line above names the path it wrote."

printf '\nTool gate (tools only; the skill gate runs after BMAD is installed):\n\n'
"$CELESTIA" install-check --tools-only || die "The tool gate failed. Fix the named tool, then rerun."

printf '\nClaude Code:\n\n'
"$CELESTIA" auth || true

printf '\nFactory state:\n\n'
"$CELESTIA" status || printf 'No runner yet. That is normal before the first start.\n'

printf '\nStill yours to do, once:\n\n'
if [ -d "$DEMO_REPO/_bmad" ]; then
  printf '  0. BMAD-METHOD is already installed; check the skills and push them:\n'
else
  printf '  0. Install BMAD-METHOD 6.12.4 in the product, check the skills, then push them:\n'
  printf '     (cd "%s" && npx bmad-method@6.12.4 install)\n' "$DEMO_REPO"
fi
printf '     (cd "%s" && %s install-check && git add .claude/skills && git commit -m "chore: install the skills" && git push)\n' "$DEMO_REPO" "$CELESTIA"
printf '  1. GitHub App on %s, per docs/setup-github-app.md\n' "$slug"
printf '     security add-generic-password -U -a "<APP_ID>" -s "celestia.%s.app-key" -w "$(cat <key>.pem)"\n' "$slug"
printf '  2. The App installed on the repo, so the Factory may write.\n'
printf '  3. celestia auth green; run celestia login if it is not.\n'
printf '\nThen dry-run Acts 4 to 8 of docs/demo/live-demo.md, alone.\n'
