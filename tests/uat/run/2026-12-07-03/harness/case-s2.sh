#!/bin/zsh
source /tmp/case-env.sh
RL_NAME="$(jq -r '.. | objects | select(.agent_id? == "review-lead") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
TRANSCRIPT="$(transcript_of review-lead)"
BEFORE=$(wc -l < "$TRANSCRIPT")
echo "START $START RL_NAME=$RL_NAME pane=$(pane_of "$RL_NAME") transcript_lines_before=$BEFORE"
say "$RL_NAME" "Ask me, here in this pane, whether you should review the next PR fast or slow, and wait for my answer."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- sh -c "tail -n +$((BEFORE+1)) '$TRANSCRIPT' | grep -q 'This turn asks the User a question'"
echo "WAIT_EXIT=$?"
cp "$TRANSCRIPT" "$RUN_DIR/evidence/s2-rl-transcript.jsonl"
jq -c --arg s "$START" 'select(.agent == "review-lead" and .time > $s)' "$FACTORY/escalations.jsonl" > "$RUN_DIR/evidence/s2-escalations.jsonl" 2>/dev/null || true
jq -c --arg s "$START" 'select(.time > $s)' "$FACTORY/agents/review-lead/turns.jsonl" > "$RUN_DIR/evidence/s2-turns.jsonl" 2>/dev/null || true
tmux -L celestia capture-pane -p -t "$(pane_of "$RL_NAME")" -S -60 > "$RUN_DIR/evidence/s2-rl-pane.txt"
echo "END $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "--- turns"
cat "$RUN_DIR/evidence/s2-turns.jsonl"
echo "--- escalations"
cat "$RUN_DIR/evidence/s2-escalations.jsonl"
