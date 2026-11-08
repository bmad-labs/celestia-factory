#!/bin/bash
# TC-7.6-01. Every bash block is copied verbatim from the case file; each prose verify command follows
# the block it checks, and its printed value is kept in the run log.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-02
cd "$PROJECT_ROOT" || exit 1
set -u

echo "===== BLOCK 1 (thin Proposal) ====="
. "$RUN_DIR/env.sh"
mkdir -p "$FACTORY_HOME/work"
git -C "$FACTORY_HOME/work" worktree add -q -B proposal/cheaper-review \
  "$FACTORY_HOME/work/operations-director" origin/main
python3 "$RUN_DIR/write-session.py" operations-director operations-director "Asmoday" >/dev/null
if [ -s "$UAT_GH_LOG" ]; then
  echo "log-present $(awk 'END {print NR}' "$UAT_GH_LOG")" > "$RUN_DIR/evidence/tc-7601-log.txt"
else
  echo "log-present 0" > "$RUN_DIR/evidence/tc-7601-log.txt"
fi
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7601-creates-before.txt" || true
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-7601-thin.json"
{"request_id": "operations-director:pr:thin", "kind": "proposal", "branch": "proposal/cheaper-review", "title": "Move the Review Lead to Sonnet", "summary": "One review costs about 10 % less.", "body": "## Metric\nSM-6: lower by about 10 %.\n\n## Past cases\n- Stories 4-2 and 4-5 replayed: both merged Gold."}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-7601-thin.json"
cat "$RUN_DIR/evidence/tc-7601-thin.json"
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7601-creates-after.txt" || true

echo "----- verify: status invalid, CF101, message names ## Evidence -----"
python3 -c 'import json,sys;
d=json.loads(open(sys.argv[1]).readline()); print(d["status"], d["code"], "## Evidence" in d["message"])' \
"$RUN_DIR/evidence/tc-7601-thin.json"
echo "----- verify: exit code 2 -----"
grep -c '^exit=2$' "$RUN_DIR/evidence/tc-7601-thin.json"
echo "----- verify: no pr create reached GitHub -----"
diff "$RUN_DIR/evidence/tc-7601-creates-before.txt" "$RUN_DIR/evidence/tc-7601-creates-after.txt"
echo "diff_exit=$?"
echo "----- verify: the log the count reads is real -----"
grep -c '^log-present [1-9][0-9]*$' "$RUN_DIR/evidence/tc-7601-log.txt"
echo "creates_before=$(cat "$RUN_DIR/evidence/tc-7601-creates-before.txt") creates_after=$(cat "$RUN_DIR/evidence/tc-7601-creates-after.txt")"

echo "===== BLOCK 2 (complete Proposal) ====="
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" operations-director operations-director "Asmoday" >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-7601-open.json"
{"request_id": "operations-director:pr:cheaper-review", "kind": "proposal", "branch": "proposal/cheaper-review", "title": "Move the Review Lead to Sonnet", "summary": "One review costs about 10 % less, and the grade does not move.", "body": "## Evidence\n- `reports/2026-11-07.md`\n- https://github.com/acme/uat211/pull/41\n\n## Metric\nSM-6: lower by about 10 %.\n\n## Past cases\n- Stories 4-2 and 4-5 replayed: both merged Gold."}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-7601-open.json"
cat "$RUN_DIR/evidence/tc-7601-open.json"
grep '"proposal/cheaper-review"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7601-calls.jsonl"
cat "$RUN_DIR/evidence/tc-7601-calls.jsonl"

echo "----- verify: ok, base main, PR number -----"
python3 -c 'import json,sys;
d=json.loads(open(sys.argv[1]).readline())["data"]; print(d["base"], d["pr"] > 0)' \
"$RUN_DIR/evidence/tc-7601-open.json"
echo "----- verify: gh call holds --head proposal/cheaper-review and --base main on one line -----"
grep -c '"--head", "proposal/cheaper-review".*"--base", "main"' "$RUN_DIR/evidence/tc-7601-calls.jsonl"
echo "----- verify: logged stdin body holds key=pr:proposal/cheaper-review: -----"
grep -c 'key=pr:proposal/cheaper-review:' "$RUN_DIR/evidence/tc-7601-calls.jsonl"
echo "----- observed: the create call and its body -----"
python3 - "$RUN_DIR/evidence/tc-7601-calls.jsonl" > "$RUN_DIR/evidence/tc-7601-create-call.txt" <<'PY'
import json, sys
for line in open(sys.argv[1]):
    call = json.loads(line)
    if call["argv"][:2] == ["pr", "create"]:
        print("argv:", call["argv"])
        print("token:", call["token"], "config_dir:", call["config_dir"])
        print("stdin:")
        print(call["stdin"])
PY
cat "$RUN_DIR/evidence/tc-7601-create-call.txt"

echo "===== CLEANUP ====="
git -C "$FACTORY_HOME/work" worktree remove --force "$FACTORY_HOME/work/operations-director"
git -C "$FACTORY_HOME/work" branch -D proposal/cheaper-review
echo "cleanup_exit=$?"
test ! -e "$FACTORY_HOME/work/operations-director" && echo "worktree-absent"
git -C "$FACTORY_HOME/work" branch --list 'proposal/*'
echo CASE_DONE
