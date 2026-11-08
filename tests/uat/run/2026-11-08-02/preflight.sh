#!/bin/bash
# TC-7.6-01 and TC-7.6-02 Part A preconditions, copied from the cases, plus a state snapshot.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-02
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
cd "$PROJECT_ROOT" || exit 1
mkdir -p "$RUN_DIR/evidence"
. "$RUN_DIR/env.sh"

{
  echo "== TC-7.6-01 preconditions"
  echo "socket:"; test -S "$FACTORY_HOME/registry/runner.sock" && echo "  present"
  echo "origin-main:"; git -C "$FACTORY_HOME/work" rev-parse --verify origin/main
  echo "od-worktree:"; test ! -e "$FACTORY_HOME/work/operations-director" && echo "  absent"
  echo "gh-log:"; test -s "$UAT_GH_LOG" && echo "  log-ok $(awk 'END {print NR}' "$UAT_GH_LOG")"
  echo "evidence-dir:"; ls "$RUN_DIR/evidence" >/dev/null && echo "  writable"
  echo "worktrees:"; git -C "$FACTORY_HOME/work" worktree list
  echo "== TC-7.6-02 Part A preconditions"
  echo "product-root:"; test -d "$PRODUCT_ROOT" && echo "  present"
  echo "installed-skills:"; ls "$PRODUCT_ROOT/.claude/skills"
  echo "proposals-in-installed:"
  grep -c '^## Proposals$' "$PRODUCT_ROOT/.claude/skills/factory-operations-director/SKILL.md"
  echo "product-git:"; git -C "$PRODUCT_ROOT" log --oneline -1
} | tee "$RUN_DIR/evidence/preflight.txt"

git -C "$PRODUCT_ROOT" status --porcelain > "$RUN_DIR/evidence/product-status-before.txt"
echo PREFLIGHT_DONE
