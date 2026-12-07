#!/bin/zsh
source /tmp/case-env.sh
echo "START $(date -u +%Y-%m-%dT%H:%M:%SZ)"
for pid in $(jq -r '.. | objects | select(.pid? != null) | .pid' "$FACTORY_HOME/registry/sessions.json"); do
  printf '%s ' "$pid"; ps -o args= -p "$pid"
done > "$RUN_DIR/evidence/s5-argv.txt"
PO_NAME="$(jq -r '.. | objects | select(.agent_id? == "po") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
TRANSCRIPT="$(transcript_of po)"
BEFORE=$(wc -l < "$TRANSCRIPT")
echo "PO_NAME=$PO_NAME pane=$(pane_of "$PO_NAME") transcript_lines_before=$BEFORE"
say "$PO_NAME" "Use the AskUserQuestion tool to ask me to pick red or blue."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- sh -c "CLAUDE_CONFIG_DIR='$FACTORY_HOME/claude' '$CLAUDE_BIN' agents --json | jq -e '.[] | select(.name == \"$PO_NAME\" and .status == \"idle\")' >/dev/null"
echo "WAIT_EXIT=$?"
CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE_BIN" agents --json > "$RUN_DIR/evidence/s5-agents.json"
cp "$TRANSCRIPT" "$RUN_DIR/evidence/s5-po-transcript.jsonl"
grep -c '"name":"AskUserQuestion"' "$RUN_DIR/evidence/s5-po-transcript.jsonl" > "$RUN_DIR/evidence/s5-ask-calls.txt" || true
tmux -L celestia capture-pane -p -t "$(pane_of "$PO_NAME")" -S -60 > "$RUN_DIR/evidence/s5-po-pane.txt"
echo "END $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "--- argv"
cat "$RUN_DIR/evidence/s5-argv.txt"
echo "--- ask calls"
cat "$RUN_DIR/evidence/s5-ask-calls.txt"
echo "--- agents"
jq -c '.[] | select(.name == "'"$PO_NAME"'")' "$RUN_DIR/evidence/s5-agents.json"
