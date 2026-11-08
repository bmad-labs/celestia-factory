#!/bin/bash
# Satisfies TC-7.6-01's precondition "`$UAT_GH_LOG` holds at least one call from TC-2.11-02".
# It is TC-2.11-02's first part verbatim: the PO opens a Plan PR on plan/epic-3 through the stand-in.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-02
cd "$PROJECT_ROOT" || exit 1
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
if [ -s "$UAT_GH_LOG" ]; then
  echo "log-present $(awk 'END {print NR}' "$UAT_GH_LOG")"
else
  echo "log-present 0"
fi
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-21102-plan-pr.json"
{"request_id": "po:pr:uat:1", "kind": "plan", "branch": "plan/epic-3", "title": "The Epic 3 plan", "summary": "Epic 3 has three Stories.", "body": "## Decided\nThree Stories."}
JSON
echo "exit=$?"
cat "$RUN_DIR/evidence/tc-21102-plan-pr.json"
echo "creates $(grep -c '"pr", "create"' "$UAT_GH_LOG")"
echo "log-lines $(awk 'END {print NR}' "$UAT_GH_LOG")"
