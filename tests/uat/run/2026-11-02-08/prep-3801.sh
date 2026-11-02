#!/bin/sh
# TC-3.8-01 preconditions, checked and prepared as the case names them.
set -u
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-08
export PROJECT_ROOT=/Users/admin/celestia-factory
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
cd "$RUN_DIR" || exit 1

echo "--- precondition 1: the hook shim exists"
test -x "$FACTORY_HOME/bin/celestia-hook"
echo "shim_exit=$?"

echo "--- precondition 2: the deploy carries the Story 3.8 hook"
deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json")
echo "deploy=$deploy"
if test -f "$FACTORY_HOME/runtime/$deploy/celestia/shared/transports/hooks/worktree_branch.py" &&
  cmp -s "$FACTORY_HOME/runtime/$deploy/celestia/shared/transports/hooks/worktree_branch.py" \
    "$PROJECT_ROOT/runtime/celestia/shared/transports/hooks/worktree_branch.py"; then
  echo 0
else
  echo 1
fi

echo "--- precondition 3: the two scratch repos, on their branches"
for pair in "setup setup/ci-workflow" "story story/3-8-row-by-branch"; do
  set -- $pair
  rm -rf "$RUN_DIR/repos/$1"
  git init --quiet -b "$2" "$RUN_DIR/repos/$1"
done
git -C "$RUN_DIR/repos/setup" branch --show-current
git -C "$RUN_DIR/repos/story" branch --show-current

echo "--- precondition 4: the evidence folder"
ls "$RUN_DIR/evidence" > /dev/null
echo "evidence_exit=$?"

echo "--- hashes of the files this case reads"
shasum -a 256 \
  "$PROJECT_ROOT/runtime/celestia/shared/transports/hooks/worktree_branch.py" \
  "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" \
  "$PROJECT_ROOT/runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py" \
  "$PROJECT_ROOT/runtime/celestia/shared/domain/rules/protected_path.py" \
  "$FACTORY_HOME/runtime/$deploy/celestia/shared/transports/hooks/worktree_branch.py" \
  "$FACTORY_HOME/runtime/$deploy/celestia/apps/hook_app.py" \
  "$FACTORY_HOME/runtime/$deploy/celestia/modules/guarding/usecases/check_tool_use_usecase.py" \
  "$FACTORY_HOME/runtime/$deploy/celestia/shared/domain/rules/protected_path.py"
