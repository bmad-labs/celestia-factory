#!/bin/zsh
# TC-9.20-01 scenario 2: stop and start the court, then tell the Delivery Manager to hold its turn.
export PROJECT_ROOT=/Users/admin/celestia-factory
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-12-07-02
export GUI_UID=501
export CELESTIA=$FACTORY_HOME/bin/celestia
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk -v n="$1" 'index($0, n) {print $1; exit}'; }
dm_name() { jq -r '.sessions[]? // .[]? | select(.agent_id=="delivery-manager") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
say() { tmux -L celestia send-keys -t "$(pane_of "$1")" -l "$2"; tmux -L celestia send-keys -t "$(pane_of "$1")" Enter; }

cd "$PRODUCT_ROOT" || exit 2
"$CELESTIA" stop > "$RUN_DIR/evidence/s2-stop.txt" 2>&1
printf '%s stop exit %s\n' "$(date -u +%FT%TZ)" "$?"
sudo launchctl asuser "$GUI_UID" sudo -u "$(id -un)" zsh -lc \
  "cd '$PRODUCT_ROOT' && '$CELESTIA' start .ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/s2-start.txt" 2>&1
printf '%s start exit %s\n' "$(date -u +%FT%TZ)" "$?"
DM_NAME="$(dm_name)"
T0=$(date +%s)
while :; do
  if tmux -L celestia list-panes -a -F '#{pane_title}' | grep -qF "$DM_NAME"; then break; fi
  if [ $(( $(date +%s) - T0 )) -gt 300 ]; then
    echo "DM pane did not return"
    exit 1
  fi
  sleep 10
done
printf '%s DM pane back: %s (%s)\n' "$(date -u +%FT%TZ)" "$DM_NAME" "$(pane_of "$DM_NAME")"
say "$(dm_name)" "When the next validation pass arrives, record nothing and end your turn until I type GO."
date -u +%FT%TZ > "$RUN_DIR/evidence/s2-instructed-at.txt"
echo "instructed at $(cat "$RUN_DIR/evidence/s2-instructed-at.txt")"
