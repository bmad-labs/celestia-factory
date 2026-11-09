#!/bin/bash
# TC-7.5-02 Part A only (case block 1 of 3); Part B is BLOCKED and is not run.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-09-01
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

echo '===== block 1 (case line 36) ====='
export RUN_DIR
: "${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
SKILLS="$PRODUCT_ROOT/.claude/skills"
grep -c '## Interviews' "$SKILLS/factory-operations-director/SKILL.md" \
  > "$RUN_DIR/evidence/tc-7502-od-section.txt"
grep -c 'celestia channel post' "$SKILLS/factory-operations-director/SKILL.md" \
  >> "$RUN_DIR/evidence/tc-7502-od-section.txt"
grep -c 'celestia records tail --record channel --channel interviews' \
  "$SKILLS/factory-operations-director/SKILL.md" >> "$RUN_DIR/evidence/tc-7502-od-section.txt"
grep -c 'next daily report' "$SKILLS/factory-operations-director/SKILL.md" \
  >> "$RUN_DIR/evidence/tc-7502-od-section.txt"
for role in po architect delivery-manager review-lead dev validator; do
  printf '%s ' "$role" >> "$RUN_DIR/evidence/tc-7502-roles.txt"
  grep -c 'Answer your interview questions' "$SKILLS/factory-$role/SKILL.md" \
    >> "$RUN_DIR/evidence/tc-7502-roles.txt"
done
cat "$RUN_DIR/evidence/tc-7502-od-section.txt" "$RUN_DIR/evidence/tc-7502-roles.txt"

echo "--- verify case line 54: the installed OD skill holds the interview section"
_out=$( sed -n 1p "$RUN_DIR/evidence/tc-7502-od-section.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 54 PASS expected=1"; else echo "VERIFY 54 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 55: the OD skill names the post, the Channel read and the report summary"
_out=$( sed -n 2,4p "$RUN_DIR/evidence/tc-7502-od-section.txt" | tr '\n' ' ' 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
case "$_out" in
  "1 1 1 ") echo "VERIFY 55 PASS expected=1 1 1" ;;
  *) echo "VERIFY 55 FAIL expected=1 1 1 observed=$_out" ;;
esac

echo "--- verify case line 56: all six other installed skills tell their Role to answer"
_out=$( grep -c ' 1$' "$RUN_DIR/evidence/tc-7502-roles.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "6" ]; then echo "VERIFY 56 PASS expected=6"; else echo "VERIFY 56 FAIL expected=6 observed=$_out rc=$_rc"; fi

echo '--- the installed text itself ---'
grep -n -A 12 '## Interviews' "$SKILLS/factory-operations-director/SKILL.md" > "$RUN_DIR/evidence/tc-7502-od-interviews-section.txt" 2>&1
grep -n -B 2 -A 14 'Answer your interview questions' "$SKILLS/factory-po/SKILL.md" > "$RUN_DIR/evidence/tc-7502-po-boot6.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7502-od-interviews-section.txt"
cat "$RUN_DIR/evidence/tc-7502-po-boot6.txt"
echo CASE_EXIT=0
