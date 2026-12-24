#!/bin/sh
# Commit files on a new branch from `main` of the scratch origin and push it.
#   push-factory-change.sh <branch> <title> <path>=<file with the new content> ...
#   PR=<n> push-factory-change.sh ...   also opens PR <n> into `main` in the stand-in, with one green check
# The branch `main` pushes straight to `main`, as a merge would. Prints the SHA.
set -eu
HARNESS_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$HARNESS_DIR/env.sh"
SCRATCH=/tmp/cfuat-37/scratch-change
BRANCH=$1
TITLE=$2
shift 2
[ -d "$SCRATCH" ] || git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" fetch -q origin
git -C "$SCRATCH" checkout -q -f -B change origin/main
for pair in "$@"; do
  mkdir -p "$SCRATCH/$(dirname "${pair%%=*}")"
  cp "${pair#*=}" "$SCRATCH/${pair%%=*}"
done
git -C "$SCRATCH" add -A -f
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "$TITLE"
git -C "$SCRATCH" push -q -f origin "change:$BRANCH"
SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$BRANCH" "$TITLE" "$SHA" "${PR:-}" <<'PY'
import json, sys

path, branch, title, sha, number = sys.argv[1:]
state = json.load(open(path, encoding="utf-8"))
if branch == "main":
    state["main_sha"] = sha
if number:
    pulls = [pull for pull in state.get("pulls", []) if pull["number"] != int(number)]
    pull = {"number": int(number), "title": title, "headRefName": branch, "headRefOid": sha, "baseRefName": "main"}
    state["pulls"] = [*pulls, pull]
    state.setdefault("checks", {})[sha] = [
        {"name": "test", "status": "completed", "conclusion": "success", "app": {"slug": "github-actions"}}
    ]
with open(path, "w", encoding="utf-8") as handle:
    json.dump(state, handle, indent=2)
PY
echo "$SHA"
