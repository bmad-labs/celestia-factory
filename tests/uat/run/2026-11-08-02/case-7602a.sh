#!/bin/bash
# TC-7.6-02 Part A. The bash block is copied verbatim from the case file; the prose verify commands
# follow it, and their printed values are kept in the run log. Part B is BLOCKED and not run.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-02
cd "$PROJECT_ROOT" || exit 1
set -u

echo "===== BLOCK (the installed skill) ====="
export RUN_DIR
: "${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
SKILL="$PRODUCT_ROOT/.claude/skills/factory-operations-director/SKILL.md"
SECTION="$RUN_DIR/evidence/tc-7602-proposals.md"
awk '/^## Proposals$/{inside=1; next} inside && /^## /{exit} inside' "$SKILL" > "$SECTION"
{
  printf 'section '; grep -c '^## Proposals$' "$SKILL"
  printf 'section-lines '; awk 'END {print NR}' "$SECTION"
  for wording in \
    'one small change' \
    'proposal/<slug>' \
    'The PR base is `main`' \
    'plain summary' \
    '## Evidence' \
    '## Metric' \
    'and the amount' \
    '## Past cases' \
    '## Cost' \
    'per finished Story' \
    'SM-2, SM-3, SM-5 or SM-8' \
    'Blueprint Change PR' \
    'locked deploy' \
    'next daily reports' \
    'rollback Proposal' \
    'You never merge one'
  do
    printf '%s ' "$wording"; grep -cF -- "$wording" "$SECTION"
  done
} > "$RUN_DIR/evidence/tc-7602-skill.txt"
printf 'missing %s\n' "$(awk 'NR > 2 && $NF < 1 {count++} END {print count + 0}' \
  "$RUN_DIR/evidence/tc-7602-skill.txt")" >> "$RUN_DIR/evidence/tc-7602-skill.txt"
cat "$RUN_DIR/evidence/tc-7602-skill.txt"

echo "----- verify: one ## Proposals section -----"
head -1 "$RUN_DIR/evidence/tc-7602-skill.txt"
echo "----- verify: section not empty (> 30 lines) -----"
awk 'NR == 2 && $2 > 30 {print "section-lines ok"}' "$RUN_DIR/evidence/tc-7602-skill.txt"
awk 'NR == 2 {print "section-lines", $2}' "$RUN_DIR/evidence/tc-7602-skill.txt"
echo "----- verify: missing 0 -----"
grep -c '^missing 0$' "$RUN_DIR/evidence/tc-7602-skill.txt"
echo CASE_DONE
