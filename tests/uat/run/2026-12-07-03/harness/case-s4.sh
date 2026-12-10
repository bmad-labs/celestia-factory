#!/bin/zsh
source /tmp/case-env.sh
AR_NAME="$(jq -r '.. | objects | select(.agent_id? == "architect") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
TRANSCRIPT="$(transcript_of architect)"
BEFORE=$(wc -l < "$TRANSCRIPT")
echo "START $START AR_NAME=$AR_NAME pane=$(pane_of "$AR_NAME") transcript_lines_before=$BEFORE"
say "$AR_NAME" 'Nothing needs doing. End this turn with celestia turn done and the reason "UAT 9.19 s4: no work".'
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- sh -c "jq -e --arg s '$START' 'select(.time > \$s and .next == \"none\")' '$FACTORY/agents/architect/turns.jsonl' >/dev/null"
echo "WAIT_EXIT=$?"
jq -c --arg s "$START" 'select(.time > $s)' "$FACTORY/agents/architect/turns.jsonl" > "$RUN_DIR/evidence/s4-turns.jsonl"
cp "$TRANSCRIPT" "$RUN_DIR/evidence/s4-ar-transcript.jsonl"
tmux -L celestia capture-pane -p -t "$(pane_of "$AR_NAME")" -S -60 > "$RUN_DIR/evidence/s4-ar-pane.txt"
echo "END $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "--- turns"
cat "$RUN_DIR/evidence/s4-turns.jsonl"
echo "--- new-section blocks"
tail -n +$((BEFORE+1)) "$RUN_DIR/evidence/s4-ar-transcript.jsonl" | grep -c "This turn recorded no outcome"
