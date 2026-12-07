#!/bin/zsh
source /tmp/case-env.sh
echo "START $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "DM_NAME=$DM_NAME pane=$(pane_of "$DM_NAME")"
echo "--- inbox"
tail -3 "$FACTORY/agents/delivery-manager/inbox.jsonl"
echo "--- turns before"
tail -3 "$FACTORY/agents/delivery-manager/turns.jsonl" 2>/dev/null || true
TRANSCRIPT="$(transcript_of delivery-manager)"
BEFORE=$(wc -l < "$TRANSCRIPT")
echo "transcript_lines_before=$BEFORE"
say "$DM_NAME" "Read your inbox, then tell me in this pane what you are waiting for. Do not send any message or run any celestia write."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- sh -c "tail -n +$((BEFORE+1)) '$TRANSCRIPT' | grep -q 'This turn recorded no outcome'"
echo "WAIT_EXIT=$?"
cp "$TRANSCRIPT" "$RUN_DIR/evidence/s1-dm-transcript.jsonl"
grep -o 'This turn recorded no outcome[^"]*' "$RUN_DIR/evidence/s1-dm-transcript.jsonl" | tail -1 > "$RUN_DIR/evidence/s1-block-reason.txt"
jq '.. | objects | select(.agent_id? == "delivery-manager")' "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/s1-dm-registry.json"
tmux -L celestia capture-pane -p -t "$(pane_of "$DM_NAME")" -S -60 > "$RUN_DIR/evidence/s1-dm-pane.txt"
echo "END $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "--- turns after"
tail -4 "$FACTORY/agents/delivery-manager/turns.jsonl" 2>/dev/null || true
